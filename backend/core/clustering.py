"""
Infralink National Clustering Engine.
Scalable Disjoint Set Union (DSU / Union-Find) over AUTO_MERGE MatchLink pairs.
Assigns authoritative national UBIDs (IN-XXXXXXXXXXXXC) and creates UBIDProfile golden records.
Supports fast incremental clustering on human review approvals.
"""

import json
import logging
from collections import defaultdict
from datetime import datetime
from typing import List, Dict, Set, Optional
from sqlalchemy.orm import Session

from backend.db.models import (
    BusinessRecord,
    MatchLink,
    UBIDProfile,
    AuditLog,
)
from backend.core.ubid import generate_national_ubid, validate_national_ubid

logger = logging.getLogger(__name__)


class NationalClusterer:
    def __init__(self, db: Session):
        self.db = db

    def assign_ubids(self) -> List[UBIDProfile]:
        """
        Builds connected components from AUTO_MERGE links and updates UBID profiles.
        Optimized for memory efficiency: only loads records involved in multi-record links.
        """
        logger.info("Executing National Scalable Clustering...")

        # 1. Fetch only AUTO_MERGE links
        links = (
            self.db.query(MatchLink.record_1_id, MatchLink.record_2_id)
            .filter(MatchLink.decision == "AUTO_MERGE")
            .all()
        )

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
            if r1 not in parent:
                parent[r1] = r1
            if r2 not in parent:
                parent[r2] = r2
            union(r1, r2)

        # Group into components
        clusters = defaultdict(list)
        for node in parent:
            root = find(node)
            clusters[root].append(node)

        multi_clusters = [m for m in clusters.values() if len(m) > 1]
        logger.info(
            "Found %d multi-record clusters across %d linked records.",
            len(multi_clusters),
            len(parent),
        )

        all_node_ids = list(parent.keys())
        record_map: Dict[str, BusinessRecord] = {}

        # Chunked fetch of records
        chunk_size = 2000
        for i in range(0, len(all_node_ids), chunk_size):
            chunk = all_node_ids[i : i + chunk_size]
            for rec in (
                self.db.query(BusinessRecord)
                .filter(BusinessRecord.id.in_(chunk))
                .all()
            ):
                record_map[rec.id] = rec

        profiles = []
        now = datetime.utcnow()

        for component in multi_clusters:
            component_records = [record_map[nid] for nid in component if nid in record_map]
            if not component_records:
                continue

            # Check if any record in cluster already has a valid national UBID
            existing_ubid = None
            for rec in component_records:
                if rec.ubid and validate_national_ubid(rec.ubid):
                    existing_ubid = rec.ubid
                    break

            # Anchor: PAN > GST > NAME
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

            # Canonical name: most frequent name in cluster
            names = [r.name for r in component_records if r.name]
            canonical_name = max(set(names), key=names.count) if names else "Unknown"

            # Canonical address: most frequent non-empty address
            addresses = [r.address for r in component_records if r.address]
            canonical_address = max(set(addresses), key=addresses.count) if addresses else None

            departments = sorted(
                list(set(r.source_department for r in component_records if r.source_department))
            )
            rec_ids = [r.id for r in component_records]

            # Upsert Profile
            profile = None
            if existing_ubid:
                profile = (
                    self.db.query(UBIDProfile)
                    .filter(UBIDProfile.ubid == existing_ubid)
                    .first()
                )

            if not profile:
                # Check anchor
                profile = (
                    self.db.query(UBIDProfile)
                    .filter(
                        UBIDProfile.anchor_type == anchor_type,
                        UBIDProfile.anchor_value == anchor_value,
                    )
                    .first()
                )

            if profile:
                ubid = profile.ubid
                merged_depts = sorted(
                    list(set((profile.source_departments or []) + departments))
                )
                profile.source_departments = merged_depts
                merged_ids = list(set((profile.record_ids or []) + rec_ids))
                profile.record_ids = merged_ids
                profile.canonical_name = canonical_name
                if canonical_address and not profile.canonical_address:
                    profile.canonical_address = canonical_address
                profile.updated_at = now
            else:
                ubid = existing_ubid or generate_national_ubid()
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

            # Stamp records with resolved canonical UBID
            for r in component_records:
                r.ubid = ubid

            profiles.append(profile)

        self.db.commit()
        logger.info("National clustering successfully updated %d profiles.", len(profiles))
        return profiles
