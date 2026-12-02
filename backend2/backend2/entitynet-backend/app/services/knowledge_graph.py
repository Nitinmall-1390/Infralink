"""
Infralink Knowledge Graph Service.

Manages graph edges between UBID profiles for:
- Entity resolution visualization
- Business relationship discovery
- Network analysis
- Graph-based search and recommendations
"""

import uuid
import logging
from datetime import datetime
from typing import List, Dict, Optional, Any, Set
from collections import defaultdict
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_, func, text

from app.models.entities import (
    Base,
    BusinessRecord,
    UBIDProfile,
    MatchLink,
    GraphEdge,
)
from app.services.ubid_generator import validate_national_ubid

logger = logging.getLogger(__name__)

# Edge type constants
class EdgeType:
    SAME_AS = "SAME_AS"           # Merged entities
    RELATED_TO = "RELATED_TO"     # General business relationship
    SUPPLIER_OF = "SUPPLIER_OF"   # A supplies B
    CUSTOMER_OF = "CUSTOMER_OF"   # A is customer of B
    SUBSIDIARY_OF = "SUBSIDIARY_OF"  # A is subsidiary of B
    PARENT_OF = "PARENT_OF"       # A is parent of B
    SHARES_ADDRESS = "SHARES_ADDRESS"
    SHARES_PHONE = "SHARES_PHONE"
    SHARES_DIRECTOR = "SHARES_DIRECTOR"
    SHARES_PAN = "SHARES_PAN"
    SHARES_GST = "SHARES_GST"
    GUARANTOR_FOR = "GUARANTOR_FOR"


class KnowledgeGraphService:
    """Service for managing and querying the knowledge graph."""
    
    def __init__(self, db: Session):
        self.db = db
    
    # ─── Edge Management ────────────────────────────────────────────────────
    
    def add_edge(
        self,
        source_ubid: str,
        target_ubid: str,
        edge_type: str,
        weight: float = 1.0,
        evidence: Optional[Dict] = None,
        source: str = "MANUAL",
    ) -> GraphEdge:
        """Add or update a graph edge."""
        # Validate UBIDs
        if not validate_national_ubid(source_ubid):
            raise ValueError(f"Invalid source UBID: {source_ubid}")
        if not validate_national_ubid(target_ubid):
            raise ValueError(f"Invalid target UBID: {target_ubid}")
        if source_ubid == target_ubid:
            raise ValueError("Source and target UBID cannot be the same")
        
        # Check if edge already exists
        existing = self.db.query(GraphEdge).filter(
            GraphEdge.source_ubid == source_ubid,
            GraphEdge.target_ubid == target_ubid,
            GraphEdge.edge_type == edge_type,
        ).first()
        
        if existing:
            # Update weight and evidence
            existing.weight = max(existing.weight, weight)
            if evidence:
                existing.evidence = {**(existing.evidence or {}), **evidence}
            existing.updated_at = datetime.utcnow()
            self.db.commit()
            return existing
        
        # Create new edge
        edge = GraphEdge(
            id=str(uuid.uuid4()),
            source_ubid=source_ubid,
            target_ubid=target_ubid,
            edge_type=edge_type,
            weight=weight,
            evidence=evidence or {},
            source=source,
        )
        self.db.add(edge)
        self.db.commit()
        return edge
    
    def add_edges_bulk(self, edges: List[Dict]) -> int:
        """Add multiple edges in bulk."""
        added = 0
        for edge_data in edges:
            try:
                self.add_edge(**edge_data)
                added += 1
            except Exception as e:
                logger.warning(f"Failed to add edge: {e}")
        return added
    
    def remove_edge(self, source_ubid: str, target_ubid: str, edge_type: str) -> bool:
        """Remove a graph edge."""
        deleted = self.db.query(GraphEdge).filter(
            GraphEdge.source_ubid == source_ubid,
            GraphEdge.target_ubid == target_ubid,
            GraphEdge.edge_type == edge_type,
        ).delete()
        self.db.commit()
        return deleted > 0
    
    def get_edge(self, source_ubid: str, target_ubid: str, edge_type: str) -> Optional[GraphEdge]:
        """Get a specific edge."""
        return self.db.query(GraphEdge).filter(
            GraphEdge.source_ubid == source_ubid,
            GraphEdge.target_ubid == target_ubid,
            GraphEdge.edge_type == edge_type,
        ).first()
    
    # ─── Query Methods ──────────────────────────────────────────────────────
    
    def get_neighbors(
        self,
        ubid: str,
        edge_types: Optional[List[str]] = None,
        direction: str = "both",  # "out", "in", "both"
        min_weight: float = 0.0,
        limit: int = 100,
    ) -> List[Dict]:
        """Get neighboring UBIDs connected to the given UBID."""
        query = self.db.query(GraphEdge)
        
        if direction == "out":
            query = query.filter(GraphEdge.source_ubid == ubid)
        elif direction == "in":
            query = query.filter(GraphEdge.target_ubid == ubid)
        else:
            query = query.filter(
                or_(GraphEdge.source_ubid == ubid, GraphEdge.target_ubid == ubid)
            )
        
        if edge_types:
            query = query.filter(GraphEdge.edge_type.in_(edge_types))
        
        if min_weight > 0:
            query = query.filter(GraphEdge.weight >= min_weight)
        
        edges = query.order_by(GraphEdge.weight.desc()).limit(limit).all()
        
        neighbors = []
        for edge in edges:
            neighbor_ubid = edge.target_ubid if edge.source_ubid == ubid else edge.source_ubid
            neighbor = self.db.query(UBIDProfile).filter(UBIDProfile.ubid == neighbor_ubid).first()
            
            neighbors.append({
                "ubid": neighbor_ubid,
                "canonical_name": neighbor.canonical_name if neighbor else "Unknown",
                "edge_type": edge.edge_type,
                "weight": edge.weight,
                "direction": "out" if edge.source_ubid == ubid else "in",
                "evidence": edge.evidence,
                "source": edge.source,
            })
        
        return neighbors
    
    def get_subgraph(
        self,
        ubid: str,
        depth: int = 2,
        edge_types: Optional[List[str]] = None,
        min_weight: float = 0.0,
    ) -> Dict[str, Any]:
        """Get subgraph around a UBID up to specified depth."""
        visited: Set[str] = set()
        nodes: Dict[str, Dict] = {}
        edges_list: List[Dict] = []
        
        def traverse(current_ubid: str, current_depth: int):
            if current_ubid in visited or current_depth > depth:
                return
            visited.add(current_ubid)
            
            # Get profile
            profile = self.db.query(UBIDProfile).filter(UBIDProfile.ubid == current_ubid).first()
            if profile:
                nodes[current_ubid] = {
                    "ubid": profile.ubid,
                    "canonical_name": profile.canonical_name,
                    "anchor_type": profile.anchor_type,
                    "anchor_value": profile.anchor_value,
                    "status": profile.status,
                    "risk_score": profile.risk_score,
                    "record_count": len(profile.record_ids) if profile.record_ids else 0,
                }
            
            # Get neighbors
            neighbors = self.get_neighbors(
                current_ubid,
                edge_types=edge_types,
                direction="both",
                min_weight=min_weight,
                limit=50,
            )
            
            for neighbor in neighbors:
                n_ubid = neighbor["ubid"]
                edges_list.append({
                    "source": current_ubid,
                    "target": n_ubid,
                    "edge_type": neighbor["edge_type"],
                    "weight": neighbor["weight"],
                    "evidence": neighbor["evidence"],
                })
                if n_ubid not in visited:
                    traverse(n_ubid, current_depth + 1)
        
        traverse(ubid, 0)
        
        return {
            "center_ubid": ubid,
            "depth": depth,
            "nodes": list(nodes.values()),
            "edges": edges_list,
            "stats": {
                "node_count": len(nodes),
                "edge_count": len(edges_list),
            },
        }
    
    def find_path(
        self,
        source_ubid: str,
        target_ubid: str,
        max_depth: int = 4,
        edge_types: Optional[List[str]] = None,
    ) -> Optional[List[Dict]]:
        """Find shortest path between two UBIDs (BFS)."""
        from collections import deque
        
        if source_ubid == target_ubid:
            return [{"ubid": source_ubid, "path": []}]
        
        queue = deque([(source_ubid, [])])
        visited = {source_ubid}
        
        while queue:
            current_ubid, path = queue.popleft()
            
            if len(path) >= max_depth:
                continue
            
            neighbors = self.get_neighbors(
                current_ubid,
                edge_types=edge_types,
                direction="both",
                limit=100,
            )
            
            for neighbor in neighbors:
                n_ubid = neighbor["ubid"]
                if n_ubid in visited:
                    continue
                
                new_path = path + [{
                    "source": current_ubid,
                    "target": n_ubid,
                    "edge_type": neighbor["edge_type"],
                    "weight": neighbor["weight"],
                }]
                
                if n_ubid == target_ubid:
                    # Found path
                    return [{"ubid": source_ubid, "path": []}] + [
                        {"ubid": step["target"], "path": new_path[:i+1]} 
                        for i, step in enumerate(new_path)
                    ]
                
                visited.add(n_ubid)
                queue.append((n_ubid, new_path))
        
        return None
    
    # ─── Graph Construction from MatchLinks ─────────────────────────────────
    
    def build_from_matchlinks(self, min_score: float = 0.70) -> int:
        """Build SAME_AS edges from AUTO_MERGE MatchLinks."""
        links = self.db.query(MatchLink).filter(
            MatchLink.decision == "AUTO_MERGE",
            MatchLink.similarity_score >= min_score,
        ).all()
        
        added = 0
        for link in links:
            # Get UBIDs for both records
            rec1 = self.db.query(BusinessRecord).filter(BusinessRecord.id == link.record_1_id).first()
            rec2 = self.db.query(BusinessRecord).filter(BusinessRecord.id == link.record_2_id).first()
            
            if rec1 and rec2 and rec1.ubid and rec2.ubid and rec1.ubid != rec2.ubid:
                self.add_edge(
                    source_ubid=rec1.ubid,
                    target_ubid=rec2.ubid,
                    edge_type=EdgeType.SAME_AS,
                    weight=link.similarity_score,
                    evidence={
                        "match_link_id": link.id,
                        "similarity_score": link.similarity_score,
                        "decision_reason": link.decision_reason,
                    },
                    source="MATCHER",
                )
                added += 1
        
        logger.info(f"Built {added} SAME_AS edges from MatchLinks")
        return added
    
    def build_from_shared_identifiers(self) -> Dict[str, int]:
        """Build edges from shared hard identifiers (PAN, GST, address) — SQLite & PostgreSQL safe."""
        counts = defaultdict(int)

        def _add_group_edges(col, edge_type: str, weight: float, evidence_key: str, min_len: int = 1):
            rows = (
                self.db.query(col, BusinessRecord.ubid)
                .filter(col.isnot(None), BusinessRecord.ubid.isnot(None))
                .all()
            )
            grouped = defaultdict(set)
            for key_val, ubid in rows:
                if key_val and len(str(key_val)) >= min_len:
                    grouped[key_val].add(ubid)
            for key_val, ubids_set in grouped.items():
                ubids = sorted(ubids_set)
                if len(ubids) < 2:
                    continue
                for i in range(len(ubids)):
                    for j in range(i + 1, len(ubids)):
                        self.add_edge(
                            source_ubid=ubids[i],
                            target_ubid=ubids[j],
                            edge_type=edge_type,
                            weight=weight,
                            evidence={evidence_key: str(key_val)[:100]},
                            source="IDENTIFIER",
                        )
                        counts[edge_type] += 1

        _add_group_edges(BusinessRecord.pan, EdgeType.SHARES_PAN, 0.95, "shared_pan")
        _add_group_edges(BusinessRecord.gst, EdgeType.SHARES_GST, 0.95, "shared_gst")
        _add_group_edges(BusinessRecord.normalized_address, EdgeType.SHARES_ADDRESS, 0.60, "shared_address", min_len=10)

        logger.info(f"Built identifier edges: {dict(counts)}")
        return dict(counts)
    
    def build_full_graph(self) -> Dict[str, int]:
        """Build complete knowledge graph from all sources."""
        results = {}
        results["matchlinks"] = self.build_from_matchlinks()
        results.update(self.build_from_shared_identifiers())
        return results
    
    # ─── Analytics ──────────────────────────────────────────────────────────
    
    def get_graph_stats(self) -> Dict[str, Any]:
        """Get graph statistics."""
        total_edges = self.db.query(GraphEdge).count()
        total_nodes = self.db.query(UBIDProfile).count()
        
        # Edge type distribution
        type_dist = self.db.query(
            GraphEdge.edge_type,
            func.count(GraphEdge.id).label("count")
        ).group_by(GraphEdge.edge_type).all()
        
        # Degree distribution (simplified)
        degree_query = """
            SELECT ubid, COUNT(*) as degree FROM (
                SELECT source_ubid as ubid FROM graph_edges
                UNION ALL
                SELECT target_ubid as ubid FROM graph_edges
            ) GROUP BY ubid
        """
        degrees = self.db.execute(text(degree_query)).fetchall()
        avg_degree = sum(d[1] for d in degrees) / len(degrees) if degrees else 0
        max_degree = max(d[1] for d in degrees) if degrees else 0
        
        return {
            "total_nodes": total_nodes,
            "total_edges": total_edges,
            "avg_degree": round(avg_degree, 2),
            "max_degree": max_degree,
            "edge_types": {t: c for t, c in type_dist},
            "density": round(total_edges / (total_nodes * (total_nodes - 1)) if total_nodes > 1 else 0, 6),
        }
    
    def get_connected_components(self, edge_types: Optional[List[str]] = None) -> List[List[str]]:
        """Find connected components in the graph (Union-Find)."""
        query = self.db.query(GraphEdge.source_ubid, GraphEdge.target_ubid)
        if edge_types:
            query = query.filter(GraphEdge.edge_type.in_(edge_types))
        
        edges = query.all()
        
        parent = {}
        
        def find(x):
            while parent.get(x, x) != x:
                parent[x] = parent.get(parent[x], parent[x])
                x = parent[x]
            return x
        
        def union(x, y):
            rx, ry = find(x), find(y)
            if rx != ry:
                parent[rx] = ry
        
        for source, target in edges:
            if source not in parent: parent[source] = source
            if target not in parent: parent[target] = target
            union(source, target)
        
        # Add isolated nodes
        all_ubids = set()
        for ubid, in self.db.query(UBIDProfile.ubid).all():
            all_ubids.add(ubid)
            if ubid not in parent:
                parent[ubid] = ubid
        
        components = defaultdict(list)
        for node in parent:
            components[find(node)].append(node)
        
        return list(components.values())


# ─── Convenience Functions ─────────────────────────────────────────────────

def get_knowledge_graph(db: Session) -> KnowledgeGraphService:
    """Factory function for dependency injection."""
    return KnowledgeGraphService(db)