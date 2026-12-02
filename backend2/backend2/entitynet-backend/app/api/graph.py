from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional, List
from pydantic import BaseModel, Field

from app.models.database import get_db, get_read_db
from app.services.knowledge_graph import KnowledgeGraphService, EdgeType

router = APIRouter()


# ─── Pydantic Models ──────────────────────────────────────────────────────────

class EdgeCreateRequest(BaseModel):
    """Request to create a graph edge."""
    source_ubid: str = Field(..., pattern=r"^IN-[A-Z0-9]{13}$")
    target_ubid: str = Field(..., pattern=r"^IN-[A-Z0-9]{13}$")
    edge_type: str = Field(..., pattern=r"^(SAME_AS|RELATED_TO|SUPPLIER_OF|CUSTOMER_OF|SUBSIDIARY_OF|PARENT_OF|SHARES_ADDRESS|SHARES_PHONE|SHARES_DIRECTOR|SHARES_PAN|SHARES_GST|GUARANTOR_FOR)$")
    weight: float = Field(default=1.0, ge=0.0, le=1.0)
    evidence: Optional[dict] = None
    source: str = Field(default="MANUAL")


class EdgeResponse(BaseModel):
    """Graph edge response."""
    id: str
    source_ubid: str
    target_ubid: str
    edge_type: str
    weight: float
    evidence: Optional[dict]
    source: str
    created_at: str
    updated_at: str


class NeighborsResponse(BaseModel):
    """Neighbors response."""
    ubid: str
    canonical_name: str
    edge_type: str
    weight: float
    direction: str
    evidence: Optional[dict]
    source: str


class SubgraphResponse(BaseModel):
    """Subgraph response."""
    center_ubid: str
    depth: int
    nodes: List[dict]
    edges: List[dict]
    stats: dict


class PathResponse(BaseModel):
    """Path response."""
    found: bool
    path: Optional[List[dict]] = None
    source_ubid: str
    target_ubid: str
    max_depth: int


class GraphStatsResponse(BaseModel):
    """Graph statistics response."""
    total_nodes: int
    total_edges: int
    avg_degree: float
    max_degree: int
    edge_types: dict
    density: float


class BuildGraphResponse(BaseModel):
    """Build graph response."""
    matchlinks: int = 0
    SHARES_PAN: int = 0
    SHARES_GST: int = 0
    SHARES_ADDRESS: int = 0


# ─── Edge Endpoints ───────────────────────────────────────────────────────────

@router.post("/api/graph/edges", response_model=EdgeResponse)
async def create_edge(
    request: EdgeCreateRequest,
    db: Session = Depends(get_db),
):
    """Create a graph edge between two UBIDs."""
    kg = KnowledgeGraphService(db)
    try:
        edge = kg.add_edge(
            source_ubid=request.source_ubid,
            target_ubid=request.target_ubid,
            edge_type=request.edge_type,
            weight=request.weight,
            evidence=request.evidence,
            source=request.source,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    return EdgeResponse(
        id=edge.id,
        source_ubid=edge.source_ubid,
        target_ubid=edge.target_ubid,
        edge_type=edge.edge_type,
        weight=edge.weight,
        evidence=edge.evidence,
        source=edge.source,
        created_at=edge.created_at.isoformat() if edge.created_at else "",
        updated_at=edge.updated_at.isoformat() if edge.updated_at else "",
    )


@router.get("/api/graph/edges/{source_ubid}/{target_ubid}/{edge_type}")
async def get_edge(
    source_ubid: str,
    target_ubid: str,
    edge_type: str,
    db: Session = Depends(get_read_db),
):
    """Get a specific edge."""
    kg = KnowledgeGraphService(db)
    edge = kg.get_edge(source_ubid, target_ubid, edge_type)
    if not edge:
        raise HTTPException(status_code=404, detail="Edge not found")
    
    return EdgeResponse(
        id=edge.id,
        source_ubid=edge.source_ubid,
        target_ubid=edge.target_ubid,
        edge_type=edge.edge_type,
        weight=edge.weight,
        evidence=edge.evidence,
        source=edge.source,
        created_at=edge.created_at.isoformat() if edge.created_at else "",
        updated_at=edge.updated_at.isoformat() if edge.updated_at else "",
    )


@router.delete("/api/graph/edges/{source_ubid}/{target_ubid}/{edge_type}")
async def delete_edge(
    source_ubid: str,
    target_ubid: str,
    edge_type: str,
    db: Session = Depends(get_db),
):
    """Delete a graph edge."""
    kg = KnowledgeGraphService(db)
    success = kg.remove_edge(source_ubid, target_ubid, edge_type)
    if not success:
        raise HTTPException(status_code=404, detail="Edge not found")
    return {"message": "Edge deleted", "source_ubid": source_ubid, "target_ubid": target_ubid, "edge_type": edge_type}


# ─── Query Endpoints ──────────────────────────────────────────────────────────

@router.get("/api/graph/neighbors/{ubid}", response_model=List[NeighborsResponse])
async def get_neighbors(
    ubid: str,
    edge_types: Optional[str] = Query(None, description="Comma-separated edge types"),
    direction: str = Query("both", pattern=r"^(out|in|both)$"),
    min_weight: float = Query(0.0, ge=0.0, le=1.0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_read_db),
):
    """Get neighboring UBIDs connected to the given UBID."""
    kg = KnowledgeGraphService(db)
    
    types = edge_types.split(",") if edge_types else None
    neighbors = kg.get_neighbors(ubid, edge_types=types, direction=direction, min_weight=min_weight, limit=limit)
    
    return neighbors


@router.get("/api/graph/subgraph/{ubid}", response_model=SubgraphResponse)
async def get_subgraph(
    ubid: str,
    depth: int = Query(2, ge=1, le=4),
    edge_types: Optional[str] = Query(None, description="Comma-separated edge types"),
    min_weight: float = Query(0.0, ge=0.0, le=1.0),
    db: Session = Depends(get_read_db),
):
    """Get subgraph around a UBID up to specified depth."""
    kg = KnowledgeGraphService(db)
    
    types = edge_types.split(",") if edge_types else None
    subgraph = kg.get_subgraph(ubid, depth=depth, edge_types=types, min_weight=min_weight)
    
    return SubgraphResponse(**subgraph)


@router.get("/api/graph/path/{source_ubid}/{target_ubid}", response_model=PathResponse)
async def find_path(
    source_ubid: str,
    target_ubid: str,
    max_depth: int = Query(4, ge=1, le=6),
    edge_types: Optional[str] = Query(None, description="Comma-separated edge types"),
    db: Session = Depends(get_read_db),
):
    """Find shortest path between two UBIDs."""
    kg = KnowledgeGraphService(db)
    
    types = edge_types.split(",") if edge_types else None
    path = kg.find_path(source_ubid, target_ubid, max_depth=max_depth, edge_types=types)
    
    return PathResponse(
        found=path is not None,
        path=path,
        source_ubid=source_ubid,
        target_ubid=target_ubid,
        max_depth=max_depth,
    )


# ─── Analytics Endpoints ──────────────────────────────────────────────────────

@router.get("/api/graph/stats", response_model=GraphStatsResponse)
async def get_graph_stats(
    db: Session = Depends(get_read_db),
):
    """Get knowledge graph statistics."""
    kg = KnowledgeGraphService(db)
    stats = kg.get_graph_stats()
    return GraphStatsResponse(**stats)


@router.get("/api/graph/components")
async def get_connected_components(
    edge_types: Optional[str] = Query(None, description="Comma-separated edge types"),
    db: Session = Depends(get_read_db),
):
    """Get connected components in the graph."""
    kg = KnowledgeGraphService(db)
    
    types = edge_types.split(",") if edge_types else None
    components = kg.get_connected_components(edge_types=types)
    
    return {
        "components": components,
        "count": len(components),
        "sizes": [len(c) for c in components],
    }


# ─── Graph Construction Endpoints ─────────────────────────────────────────────

@router.post("/api/graph/build/matchlinks", response_model=BuildGraphResponse)
async def build_from_matchlinks(
    min_score: float = Query(0.70, ge=0.0, le=1.0),
    db: Session = Depends(get_db),
):
    """Build SAME_AS edges from AUTO_MERGE MatchLinks."""
    kg = KnowledgeGraphService(db)
    count = kg.build_from_matchlinks(min_score=min_score)
    return BuildGraphResponse(matchlinks=count)


@router.post("/api/graph/build/identifiers", response_model=BuildGraphResponse)
async def build_from_identifiers(
    db: Session = Depends(get_db),
):
    """Build edges from shared hard identifiers (PAN, GST, address, phone)."""
    kg = KnowledgeGraphService(db)
    counts = kg.build_from_shared_identifiers()
    return BuildGraphResponse(**counts)


@router.post("/api/graph/build/full", response_model=BuildGraphResponse)
async def build_full_graph(
    db: Session = Depends(get_db),
):
    """Build complete knowledge graph from all sources."""
    kg = KnowledgeGraphService(db)
    results = kg.build_full_graph()
    return BuildGraphResponse(**results)


# ─── Edge Types Reference ─────────────────────────────────────────────────────

@router.get("/api/graph/edge-types")
async def get_edge_types():
    """Get available edge types with descriptions."""
    return {
        "edge_types": [
            {"type": EdgeType.SAME_AS, "description": "Two UBIDs represent the same entity (merged)", "weight_range": "0.7-1.0"},
            {"type": EdgeType.RELATED_TO, "description": "General business relationship", "weight_range": "0.3-0.8"},
            {"type": EdgeType.SUPPLIER_OF, "description": "A supplies B", "weight_range": "0.5-0.9"},
            {"type": EdgeType.CUSTOMER_OF, "description": "A is customer of B", "weight_range": "0.5-0.9"},
            {"type": EdgeType.SUBSIDIARY_OF, "description": "A is subsidiary of B", "weight_range": "0.7-1.0"},
            {"type": EdgeType.PARENT_OF, "description": "A is parent of B", "weight_range": "0.7-1.0"},
            {"type": EdgeType.SHARES_ADDRESS, "description": "Entities sharing same address", "weight_range": "0.4-0.7"},
            {"type": EdgeType.SHARES_PHONE, "description": "Entities sharing same phone", "weight_range": "0.5-0.8"},
            {"type": EdgeType.SHARES_DIRECTOR, "description": "Entities sharing same director/officer", "weight_range": "0.6-0.9"},
            {"type": EdgeType.SHARES_PAN, "description": "Entities sharing same PAN", "weight_range": "0.9-1.0"},
            {"type": EdgeType.SHARES_GST, "description": "Entities sharing same GST", "weight_range": "0.9-1.0"},
            {"type": EdgeType.GUARANTOR_FOR, "description": "Financial guarantee relationship", "weight_range": "0.7-0.9"},
        ]
    }