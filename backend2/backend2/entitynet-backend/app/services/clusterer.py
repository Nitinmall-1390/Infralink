"""
EntityNet / Infralink Clusterer Service (National Scale, Zero Collisions).
"""

from collections import defaultdict, deque
from datetime import datetime
from typing import List, Dict, Set
from sqlalchemy.orm import Session
from sqlalchemy import or_
from app.models.database import BusinessRecord, MatchLink, UBIDProfile, AuditLog
from app.services.ubid_generator import (
    generate_national_ubid,
    validate_national_ubid,
    generate_ubid_for_cluster,
)


class Clusterer:
    def __init__(self, db: Session):
        self.db = db

    def assign_ubids(self) -> List[UBIDProfile]:
        """
        Build clusters from AUTO_MERGE links using lightweight Union-Find on edges only,
        avoiding loading all 1.73M records into memory.
        """
        links = self.db.query(MatchLink.record_1_id, MatchLink.record_2_id).filter(
            MatchLink.decision == "AUTO_MERGE"
        ).all()

        parent = {}

        def find(i):
            path = []
            while i in parent and parent[i] != i:
                path.append(i)
                i = parent[i]
            for node in path:
                parent[node] = i
            return i

        def union(i, j):
            root_i = find(i)
            root_j = find(j)
            if root_i != root_j:
                parent[root_i] = root_j

        for r1, r2 in links:
            if r1 not in parent: parent[r1] = r1
            if r2 not in parent: parent[r2] = r2
            union(r1, r2)

        clusters = defaultdict(list)
        for node in parent:
            root = find(node)
            clusters[root].append(node)

        multi_clusters = [members for members in clusters.values() if len(members) > 1]

        all_node_ids = list(parent.keys())
        record_map: Dict[str, BusinessRecord] = {}
        batch_size = 2000
        for i in range(0, len(all_node_ids), batch_size):
            chunk = all_node_ids[i:i + batch_size]
            for rec in self.db.query(BusinessRecord).filter(BusinessRecord.id.in_(chunk)).all():
                record_map[rec.id] = rec

        profiles = []
        now = datetime.utcnow()

        for component in multi_clusters:
            component_records = [record_map[node_id] for node_id in component if node_id in record_map]
            if not component_records:
                continue

            existing_ubid = None
            for rec in component_records:
                if rec.ubid and validate_national_ubid(rec.ubid):
                    existing_ubid = rec.ubid
                    break

            anchor_type = "NAME"
            anchor_value = component_records[0].name
            for rec in component_records:
                if rec.pan:
                    anchor_type = "PAN"
                    anchor_value = rec.pan
                    break
                elif rec.gst and anchor_type != "PAN":
                    anchor_type = "GST"
                    anchor_value = rec.gst

            names = [r.name for r in component_records if r.name]
            canonical_name = max(set(names), key=names.count) if names else "Unknown"

            addresses = [r.address for r in component_records if r.address]
            canonical_address = max(set(addresses), key=addresses.count) if addresses else None

            departments = sorted(list(set(r.source_department for r in component_records if r.source_department)))
            rec_ids = [r.id for r in component_records]

            profile = None
            if existing_ubid:
                profile = self.db.query(UBIDProfile).filter(UBIDProfile.ubid == existing_ubid).first()

            if not profile:
                profile = self.db.query(UBIDProfile).filter(
                    UBIDProfile.anchor_type == anchor_type,
                    UBIDProfile.anchor_value == anchor_value,
                ).first()

            if profile:
                ubid = profile.ubid
                profile.source_departments = sorted(list(set((profile.source_departments or []) + departments)))
                profile.record_ids = list(set((profile.record_ids or []) + rec_ids))
                profile.canonical_name = canonical_name
                if canonical_address and not profile.canonical_address:
                    profile.canonical_address = canonical_address
                profile.updated_at = now
            else:
                # Use centralized UBID generator with anchor-based lookup
                ubid = generate_ubid_for_cluster(
                    db=self.db,
                    anchor_type=anchor_type,
                    anchor_value=anchor_value,
                    existing_ubid=existing_ubid,
                )
                profile = UBIDProfile(
                    ubid=ubid,
                    canonical_name=canonical_name,
                    canonical_address=canonical_address,
                    anchor_type=anchor_type,
                    anchor_value=anchor_value,
                    status="ACTIVE",
                    risk_score=0.0,
                    source_departments=departments,
                    record_ids=rec_ids,
                    created_at=now,
                    updated_at=now,
                )
                self.db.add(profile)

            for rec in component_records:
                rec.ubid = ubid

            profiles.append(profile)

        self.db.commit()
        return profiles

    def assign_ubids_for_records(self, seed_record_ids: Set[str]) -> List[UBIDProfile]:
        """
        Fast O(component_size) incremental clustering for newly uploaded records or approved pairs.
        Avoids scanning all 524k+ MatchLinks in large databases.
        """
        if not seed_record_ids:
            return []

        visited: Set[str] = set(seed_record_ids)
        frontier: deque[str] = deque(seed_record_ids)
        edges = []

        while frontier:
            batch_ids = [frontier.popleft() for _ in range(min(len(frontier), 200))]
            links = self.db.query(MatchLink.record_1_id, MatchLink.record_2_id).filter(
                MatchLink.decision == "AUTO_MERGE",
                or_(MatchLink.record_1_id.in_(batch_ids), MatchLink.record_2_id.in_(batch_ids)),
            ).all()
            for r1, r2 in links:
                edges.append((r1, r2))
                for nxt in (r1, r2):
                    if nxt not in visited:
                        visited.add(nxt)
                        frontier.append(nxt)

        parent = {rid: rid for rid in visited}

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        for r1, r2 in edges:
            ri, rj = find(r1), find(r2)
            if ri != rj:
                parent[ri] = rj

        clusters = defaultdict(list)
        for rid in visited:
            clusters[find(rid)].append(rid)

        recs = self.db.query(BusinessRecord).filter(BusinessRecord.id.in_(visited)).all()
        record_map = {r.id: r for r in recs}

        profiles: List[UBIDProfile] = []
        now = datetime.utcnow()

        for member_ids in clusters.values():
            comp_recs = [record_map[nid] for nid in member_ids if nid in record_map]
            if not comp_recs:
                continue

            existing_ubid = None
            for rec in comp_recs:
                if rec.ubid and validate_national_ubid(rec.ubid):
                    existing_ubid = rec.ubid
                    break

            anchor_type = "NAME"
            anchor_value = comp_recs[0].name
            for rec in comp_recs:
                if rec.pan:
                    anchor_type = "PAN"
                    anchor_value = rec.pan
                    break
                elif rec.gst and anchor_type != "PAN":
                    anchor_type = "GST"
                    anchor_value = rec.gst

            names = [r.name for r in comp_recs if r.name]
            canonical_name = max(set(names), key=names.count) if names else "Unknown"
            addresses = [r.address for r in comp_recs if r.address]
            canonical_address = max(set(addresses), key=addresses.count) if addresses else None
            departments = sorted(list({r.source_department for r in comp_recs if r.source_department}))
            rec_ids = [r.id for r in comp_recs]

            profile = None
            if existing_ubid:
                profile = self.db.query(UBIDProfile).filter(UBIDProfile.ubid == existing_ubid).first()
            if not profile and anchor_type in ("PAN", "GST"):
                profile = self.db.query(UBIDProfile).filter(
                    UBIDProfile.anchor_type == anchor_type,
                    UBIDProfile.anchor_value == anchor_value,
                ).first()

            if profile:
                ubid = profile.ubid
                profile.source_departments = sorted(list(set((profile.source_departments or []) + departments)))
                profile.record_ids = list(set((profile.record_ids or []) + rec_ids))
                profile.canonical_name = canonical_name
                if canonical_address and not profile.canonical_address:
                    profile.canonical_address = canonical_address
                profile.updated_at = now
            else:
                ubid = generate_ubid_for_cluster(
                    db=self.db,
                    anchor_type=anchor_type,
                    anchor_value=anchor_value,
                    existing_ubid=existing_ubid,
                )
                profile = UBIDProfile(
                    ubid=ubid,
                    canonical_name=canonical_name,
                    canonical_address=canonical_address,
                    anchor_type=anchor_type,
                    anchor_value=anchor_value,
                    status="ACTIVE",
                    risk_score=0.0,
                    source_departments=departments,
                    record_ids=rec_ids,
                    created_at=now,
                    updated_at=now,
                )
                self.db.add(profile)

            for rec in comp_recs:
                rec.ubid = ubid
            profiles.append(profile)

        self.db.commit()
        return profiles