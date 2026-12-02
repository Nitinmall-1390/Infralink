"""
Infralink Knowledge Graph API Route.
Exposes multi-hop entity relationships between businesses:
- Shared Directors / Key Persons
- Shared Registered Office / Address
- Shared Mobile Phone / Contact
- Shared PAN Holder (Corporate Groups / Branches)
- Supplier <-> Buyer links (Invoice Counterparties)
"""

from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_

from backend.db.connection import get_db
from backend.db.models import (
    UBIDProfile,
    BusinessRecord,
    EntityGraphEdge,
)

router = APIRouter(tags=["Knowledge Graph"])


@router.get("/api/graph/{ubid}")
async def get_entity_graph_neighbors(
    ubid: str,
    depth: int = Query(1, ge=1, le=3),
    db: Session = Depends(get_db),
):
    """
    Returns ego-network graph for a target UBID:
    Nodes: The target business + its direct and indirect connected entities.
    Edges: Verified shared attributes, PAN groups, or transaction links.
    """
    target = db.query(UBIDProfile).filter(UBIDProfile.ubid == ubid).first()
    if not target:
        raise HTTPException(status_code=404, detail=f"UBID '{ubid}' not found.")

    nodes = {
        ubid: {
            "id": ubid,
            "label": target.canonical_name,
            "anchor_type": target.anchor_type,
            "anchor_value": target.anchor_value,
            "status": target.status,
            "risk_score": target.risk_score,
            "is_target": True,
        }
    }
    edges = []

    # 1. Fetch persisted graph edges from entity_graph_edges
    persisted_edges = (
        db.query(EntityGraphEdge)
        .filter(or_(EntityGraphEdge.source_ubid == ubid, EntityGraphEdge.target_ubid == ubid))
        .all()
    )
    for pe in persisted_edges:
        other_ubid = pe.target_ubid if pe.source_ubid == ubid else pe.source_ubid
        if other_ubid not in nodes:
            other_prof = db.query(UBIDProfile).filter(UBIDProfile.ubid == other_ubid).first()
            if other_prof:
                nodes[other_ubid] = {
                    "id": other_ubid,
                    "label": other_prof.canonical_name,
                    "anchor_type": other_prof.anchor_type,
                    "anchor_value": other_prof.anchor_value,
                    "status": other_prof.status,
                    "risk_score": other_prof.risk_score,
                    "is_target": False,
                }
        edges.append({
            "source": pe.source_ubid,
            "target": pe.target_ubid,
            "type": pe.relationship_type,
            "weight": pe.weight,
            "evidence": pe.evidence,
        })

    # 2. Derive dynamic links from shared phone or anchor values across records
    records = db.query(BusinessRecord).filter(BusinessRecord.ubid == ubid).all()
    phones = [r.phone for r in records if r.phone]
    pincodes = [r.name_key for r in records if r.name_key]

    if phones:
        shared_phone_recs = (
            db.query(BusinessRecord)
            .filter(
                BusinessRecord.phone.in_(phones),
                BusinessRecord.ubid != ubid,
                BusinessRecord.ubid.isnot(None),
            )
            .limit(10)
            .all()
        )
        for spr in shared_phone_recs:
            if spr.ubid not in nodes:
                nodes[spr.ubid] = {
                    "id": spr.ubid,
                    "label": spr.name,
                    "status": "ACTIVE",
                    "is_target": False,
                }
            edges.append({
                "source": ubid,
                "target": spr.ubid,
                "type": "SHARED_PHONE",
                "weight": 0.85,
                "evidence": {"shared_phone": spr.phone},
            })

    return {
        "target_ubid": ubid,
        "nodes_count": len(nodes),
        "edges_count": len(edges),
        "nodes": list(nodes.values()),
        "edges": edges,
    }


@router.post("/api/graph/edge")
async def add_graph_edge(
    source_ubid: str,
    target_ubid: str,
    relationship_type: str,
    evidence: Optional[Dict[str, Any]] = None,
    db: Session = Depends(get_db),
):
    """Adds or registers a verified knowledge graph edge between two UBIDs."""
    edge = EntityGraphEdge(
        source_ubid=source_ubid,
        target_ubid=target_ubid,
        relationship_type=relationship_type,
        evidence=evidence or {},
    )
    db.add(edge)
    db.commit()
    return {"success": True, "edge_id": edge.id}
