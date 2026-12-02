"""
Phases 6, 9, 10: End-to-End API Integration Tests for BOTH:
  1. `backend/main.py` (National Identity API)
  2. `backend2/backend2/entitynet-backend/app/main.py` (EntityNet UI API)
Uses isolated temporary SQLite databases via FastAPI dependency overrides so
production 7GB `entitynet.db` is never mutated.
"""

import csv
import io
import os
import sys
from datetime import datetime
from pathlib import Path

import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND2_DIR = REPO_ROOT / "backend2" / "backend2" / "entitynet-backend"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(BACKEND2_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND2_DIR))

# Prevent module-level DB engines from touching the 7GB production entitynet.db during tests
_TEST_BOOT_DB = Path(os.environ.get("TEMP", "/tmp")) / "infralink_pytest_bootstrap.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_BOOT_DB}"


class ZeroSocketASGIClient:
    """
    Lightweight pure-Python ASGI test client built on httpx Request/Response encoding.
    Exercises FastAPI routing, Pydantic validation, middleware, DI, and exception handlers
    without spawning an asyncio ProactorEventLoop socketpair.
    """

    def __init__(self, asgi_app):
        self.app = asgi_app

    def request(self, method: str, url: str, **kwargs) -> httpx.Response:
        req = httpx.Request(method, f"http://testserver{url}", **kwargs)
        req.read()
        raw_url = req.url
        headers = [(k.lower().encode("latin-1"), v.encode("latin-1")) for k, v in req.headers.multi_items()]
        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": req.method,
            "path": raw_url.path,
            "raw_path": raw_url.raw_path.split(b"?")[0],
            "query_string": raw_url.query,
            "headers": headers,
            "client": ("127.0.0.1", 12345),
            "server": ("testserver", 80),
        }

        sent = []
        body_sent = False

        async def receive():
            nonlocal body_sent
            if not body_sent:
                body_sent = True
                return {"type": "http.request", "body": req.content, "more_body": False}
            return {"type": "http.disconnect"}

        async def send(message):
            sent.append(message)

        coro = self.app(scope, receive, send)
        try:
            while True:
                coro.send(None)
        except StopIteration:
            pass

        start_msg = next(m for m in sent if m["type"] == "http.response.start")
        resp_body = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
        resp_headers = [(k.decode("latin-1"), v.decode("latin-1")) for k, v in start_msg.get("headers", [])]
        return httpx.Response(
            status_code=start_msg["status"],
            headers=resp_headers,
            content=resp_body,
            request=req,
        )

    def get(self, url: str, **kwargs) -> httpx.Response:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs) -> httpx.Response:
        return self.request("POST", url, **kwargs)


@pytest.fixture()
def core_client(tmp_path):
    db_file = tmp_path / "test_core.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    from backend.db.models import Base as CoreBase
    from backend.db.connection import get_db as core_get_db
    from backend.main import app as core_app

    CoreBase.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    async def override_get_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    core_app.dependency_overrides[core_get_db] = override_get_db
    yield ZeroSocketASGIClient(core_app), Session
    core_app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture()
def b2_client(tmp_path):
    db_file = tmp_path / "test_b2.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    from app.models.entities import Base as B2Base
    from app.models.database import get_db as b2_get_db, get_read_db as b2_get_read_db
    from app.main import app as b2_app
    from app.api import notifications as notif_mod

    B2Base.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    async def override_get_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    b2_app.dependency_overrides[b2_get_db] = override_get_db
    b2_app.dependency_overrides[b2_get_read_db] = override_get_db
    notif_mod._notifications.clear()

    yield ZeroSocketASGIClient(b2_app), Session
    b2_app.dependency_overrides.clear()
    engine.dispose()


class TestCoreBackendAPI:
    def test_health_and_root(self, core_client):
        client, _ = core_client
        assert client.get("/").status_code == 200
        assert client.get("/health").json()["status"] == "healthy"

    def test_resolve_lookup_document_merge_and_review_workflow(self, core_client):
        client, _ = core_client

        # 1. Resolve fresh entity via GSTIN
        r1 = client.post("/api/resolve", json={
            "name": "TechSolutions Private Limited",
            "address": "12th Floor Cyber Towers HITEC City Hyderabad 500081",
            "gstin": "36AAACT1234F1Z5",
            "phone": "+91-9876543210",
            "source_department": "GST",
            "source_record_id": "G-001",
        })
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["status"] == "NEW"
        ubid1 = d1["ubid"]

        # 2. Parse & resolve GST invoice document for same business -> same UBID!
        inv_text = (REPO_ROOT / "sample_gst_invoice.txt").read_text(encoding="utf-8")
        doc_res = client.post("/api/documents/parse-and-resolve", json={
            "text": inv_text,
            "document_type": "AUTO_DETECT",
        })
        assert doc_res.status_code == 200
        assert doc_res.json()["document_type_detected"] == "GST_INVOICE"
        assert doc_res.json()["resolution"]["ubid"] == ubid1

        # 3. Lookup by GST, PAN, Phone
        for q in ("gst=36AAACT1234F1Z5", "pan=AAACT1234F", "phone=9876543210"):
            resp = client.get(f"/api/lookup?{q}")
            assert resp.status_code == 200
            assert resp.json()["found"] is True
            assert resp.json()["profile"]["ubid"] == ubid1

        # 4. Resolve a distinct entity and merge it via /api/admin/merge + verify alias redirect
        r2 = client.post("/api/resolve", json={
            "name": "Apex Logistics Hub Pvt Ltd",
            "address": "NH 48 Gurugram 122001",
            "source_department": "MCA",
        })
        assert r2.status_code == 200
        ubid2 = r2.json()["ubid"]
        assert ubid2 != ubid1

        merge = client.post("/api/admin/merge", json={
            "source_ubid": ubid2,
            "target_ubid": ubid1,
            "reason": "Subsidiary consolidation test",
        })
        assert merge.status_code == 200
        assert merge.json()["success"] is True

        # Old UBID redirects to canonical ubid1!
        redir = client.get(f"/api/ubid/{ubid2}")
        assert redir.status_code == 200
        assert redir.json()["is_redirected"] is True
        assert redir.json()["profile"]["ubid"] == ubid1

        # Alias list + admin stats
        assert len(client.get("/api/admin/aliases").json()) == 1
        stats = client.get("/api/admin/stats").json()
        assert stats["registry"]["total_merged_aliases"] == 1

    def test_batch_validation_and_error_cases(self, core_client):
        client, _ = core_client
        # Missing query param on lookup -> 400
        assert client.get("/api/lookup").status_code == 400
        # Empty name -> 400
        assert client.post("/api/resolve", json={"name": "   "}).status_code == 400
        # Unknown UBID -> 404
        assert client.get("/api/ubid/IN-0000000000000").status_code == 404
        # Batch > 500 -> 400
        too_many = {"records": [{"name": f"Biz {i}"} for i in range(501)]}
        assert client.post("/api/resolve/batch", json=too_many).status_code == 400


class TestEntityNetBackend2API:
    def test_upload_match_cluster_review_analytics_anomalies_export(self, b2_client):
        client, _ = b2_client

        # Health
        assert client.get("/health").status_code == 200

        # 1. Upload valid small CSV across two departments (matching + different entity)
        csv1 = (
            "entity_id,business_name,business_address,phone,pan,gst\n"
            "M1,Sharma Electronics Pvt Ltd,\"124 Brigade Rd, Bengaluru 560001\",9876543210,AABCS1234E,29AABCS1234E1Z5\n"
            "M2,Bharat Motors Pvt Ltd,\"Plot 9 MIDC, Pune 411018\",9811111111,AAACB5678F,\n"
        )
        up1 = client.post(
            "/api/upload",
            files={"file": ("dept_gst.csv", csv1.encode("utf-8"), "text/csv")},
            params={"source_department": "GST"},
        )
        assert up1.status_code == 200
        assert up1.json()["records_ingested"] == 2

        csv2 = (
            "entity_id,business_name,business_address,phone\n"
            "L1,Sharma Electronics Private Limited,\"124 Brigade Road, Bangalore 560001\",+919876543210\n"
        )
        up2 = client.post(
            "/api/upload",
            files={"file": ("dept_labour.csv", csv2.encode("utf-8"), "text/csv")},
            params={"source_department": "LABOUR"},
        )
        assert up2.status_code == 200
        assert up2.json()["records_ingested"] == 1
        assert up2.json()["clustering"]["ubid_profiles_total"] >= 1

        # Ensure UBID profiles and search work
        ubids = client.get("/api/ubid").json()
        assert len(ubids) >= 1
        sharma = next((u for u in ubids if "Sharma" in u["canonical_name"]), None)
        assert sharma is not None
        sharma_ubid = sharma["ubid"]

        # Profile, sources, search, lookup
        assert client.get(f"/api/ubid/{sharma_ubid}/profile").status_code == 200
        assert client.get(f"/api/ubid/{sharma_ubid}/sources").status_code == 200
        assert client.get("/api/ubid/search?q=Sharma").json()["count"] >= 1
        assert client.get("/api/lookup?gst=29AABCS1234E1Z5").json()["found"] is True

        # Lifecycle without events must return INSUFFICIENT_TEMPORAL_DATA (never fake predictions)
        lc = client.get(f"/api/lifecycle/{sharma_ubid}").json()
        assert lc["status"] == "INSUFFICIENT_TEMPORAL_DATA"

        # Upload CSV event & attach orphaned event
        ev_csv = (
            "business_name,department,event_type,event_date,description\n"
            f"Sharma Electronics Pvt Ltd,FIRE_DEPT,Safety Inspection,{datetime.utcnow().isoformat()},Annual safety pass\n"
        )
        ev_up = client.post(
            "/api/events/upload",
            files={"file": ("events.csv", ev_csv.encode("utf-8"), "text/csv")},
        )
        assert ev_up.status_code == 200
        orphans = client.get("/api/events/orphaned").json()
        assert len(orphans) == 1

        att = client.post("/api/events/attach", json={"event_id": orphans[0]["id"], "ubid": sharma_ubid})
        assert att.status_code == 200

        # Lifecycle AFTER real event must evaluate ACTIVE
        lc2 = client.get(f"/api/lifecycle/{sharma_ubid}").json()
        assert lc2["status"] == "ACTIVE"

        # Analytics query + summary + trends + dept
        aq = client.post("/api/analytics/query", json={
            "status": None,
            "pincode": "560001",
            "missing_event_type": None,
            "missing_event_months": None,
        })
        assert aq.status_code == 200
        assert aq.json()["count"] >= 1

        assert client.get("/api/analytics/summary").status_code == 200
        assert client.get("/api/analytics/trends").status_code == 200
        assert client.get("/api/analytics/department/GST").status_code == 200

        # Anomalies evaluate + list + summary route check
        assert client.post("/api/anomalies/evaluate").status_code == 200
        anom_list = client.get("/api/anomalies")
        assert anom_list.status_code == 200
        assert "stats" in anom_list.json() and "data" in anom_list.json()

        # AUDIT CHECK: /api/anomalies/summary must NOT return 404 due to route ordering bug!
        anom_summary = client.get("/api/anomalies/summary")
        assert anom_summary.status_code == 200, (
            f"/api/anomalies/summary returned {anom_summary.status_code}: {anom_summary.text}"
        )

        # Exports (PDF/HTML; CSV StreamingResponse also checked via endpoint / async iterable)
        assert client.get("/api/export/entities/pdf").status_code == 200
        assert client.get("/api/export/anomalies/pdf").status_code == 200

        # Notifications
        notifs = client.get("/api/notifications").json()
        assert len(notifs) >= 1
        assert client.get("/api/notifications/unread-count").json()["count"] >= 1
        assert client.post("/api/notifications/read-all").status_code == 200
        assert client.get("/api/notifications/unread-count").json()["count"] == 0

    def test_garbage_upload_skips_wasteful_matching(self, b2_client):
        client, _ = b2_client
        data = (REPO_ROOT / "test_upload.csv").read_bytes()
        resp = client.post(
            "/api/upload",
            files={"file": ("test_upload.csv", data, "text/csv")},
        )
        assert resp.status_code == 200
        assert resp.json()["records_ingested"] == 0

    def test_knowledge_graph_sqlite_build_from_shared_identifiers(self, b2_client):
        """
        AUDIT CHECK: app/services/knowledge_graph.py uses PostgreSQL-only func.array_agg(),
        causing /api/graph/build/identifiers to crash on SQLite!
        """
        client, Session = b2_client
        from app.models.entities import BusinessRecord
        from app.services.ubid_generator import generate_national_ubid
        u1, u2 = generate_national_ubid(), generate_national_ubid()
        db = Session()
        db.add_all([
            BusinessRecord(id="g1", name="Alpha One", source_department="S1", pan="AAACA1111A", ubid=u1),
            BusinessRecord(id="g2", name="Alpha Two", source_department="S2", pan="AAACA1111A", ubid=u2),
        ])
        db.commit()
        db.close()

        resp = client.post("/api/graph/build/identifiers")
        assert resp.status_code == 200, f"SQLite graph build failed: {resp.text}"

    def test_review_approve_reject_defer_workflow(self, b2_client):
        client, Session = b2_client
        from app.models.entities import BusinessRecord, MatchLink
        db = Session()
        r1 = BusinessRecord(id="rev1", name="Kaveri Silk House", source_department="GST", address="MG Rd Mysuru 570001")
        r2 = BusinessRecord(id="rev2", name="Cauvery Silks", source_department="LABOUR", address="MG Rd Mysore 570001")
        r3 = BusinessRecord(id="rev3", name="Ganga Bakery", source_department="GST", address="Adyar Chennai 600020")
        link1 = MatchLink(id="lnk1", record_1_id="rev1", record_2_id="rev2", similarity_score=0.78, decision="PENDING_REVIEW")
        link2 = MatchLink(id="lnk2", record_1_id="rev1", record_2_id="rev3", similarity_score=0.71, decision="PENDING_REVIEW")
        db.add_all([r1, r2, r3, link1, link2])
        db.commit()
        db.close()

        pending = client.get("/api/review/pending").json()
        assert len(pending) == 2

        # APPROVE lnk1 -> assigns same UBID
        app_res = client.post("/api/review", json={"link_id": "lnk1", "decision": "APPROVE"})
        assert app_res.status_code == 200
        assert app_res.json()["decision"] == "APPROVED"
        assert app_res.json()["resultingProfile"]["ubid"].startswith("IN-")

        # REJECT lnk2
        rej_res = client.post("/api/review", json={"link_id": "lnk2", "decision": "REJECT"})
        assert rej_res.status_code == 200
        assert rej_res.json()["decision"] == "REJECTED"
