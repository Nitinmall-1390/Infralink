# Graph Report - Infralink  (2026-05-07)

## Corpus Check
- 66 files · ~55,933 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 205 nodes · 216 edges · 39 communities (38 shown, 1 thin omitted)
- Extraction: 86% EXTRACTED · 14% INFERRED · 0% AMBIGUOUS · INFERRED: 31 edges (avg confidence: 0.7)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `aa72468e`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- [[_COMMUNITY_Community 0|Community 0]]
- [[_COMMUNITY_Community 1|Community 1]]
- [[_COMMUNITY_Community 2|Community 2]]
- [[_COMMUNITY_Community 3|Community 3]]
- [[_COMMUNITY_Community 4|Community 4]]
- [[_COMMUNITY_Community 6|Community 6]]
- [[_COMMUNITY_Community 7|Community 7]]
- [[_COMMUNITY_Community 8|Community 8]]
- [[_COMMUNITY_Community 9|Community 9]]
- [[_COMMUNITY_Community 10|Community 10]]
- [[_COMMUNITY_Community 11|Community 11]]
- [[_COMMUNITY_Community 14|Community 14]]
- [[_COMMUNITY_Community 15|Community 15]]

## God Nodes (most connected - your core abstractions)
1. `Clusterer` - 11 edges
2. `EntityMatcher` - 10 edges
3. `LifecycleService` - 9 edges
4. `AuditLog` - 7 edges
5. `upload_file()` - 6 edges
6. `BusinessRecord` - 6 edges
7. `MatchLink` - 5 edges
8. `SiameseMatcher` - 5 edges
9. `useLanguage()` - 5 edges
10. `re_run_full_pipeline()` - 4 edges

## Surprising Connections (you probably didn't know these)
- `run_clustering()` --calls--> `Clusterer`  [INFERRED]
  backend2/backend2/entitynet-backend/app/api/cluster.py → backend2/backend2/entitynet-backend/app/services/clusterer.py
- `re_run_full_pipeline()` --calls--> `EntityMatcher`  [INFERRED]
  backend2/backend2/entitynet-backend/app/api/cluster.py → backend2/backend2/entitynet-backend/app/services/matcher.py
- `attach_event()` --calls--> `AuditLog`  [INFERRED]
  backend2/backend2/entitynet-backend/app/api/events.py → backend2/backend2/entitynet-backend/app/models/database.py
- `run_matching()` --calls--> `EntityMatcher`  [INFERRED]
  backend2/backend2/entitynet-backend/app/api/match.py → backend2/backend2/entitynet-backend/app/services/matcher.py
- `upload_file()` --calls--> `EntityMatcher`  [INFERRED]
  backend2/backend2/entitynet-backend/app/api/upload.py → backend2/backend2/entitynet-backend/app/services/matcher.py

## Communities (39 total, 1 thin omitted)

### Community 0 - "Community 0"
Cohesion: 0.08
Nodes (4): LanguageToggle(), LanguageProvider(), useLanguage(), Dashboard()

### Community 1 - "Community 1"
Cohesion: 0.1
Nodes (18): evaluate_anomalies(), Triggers anomaly detection engine for all businesses.     Detects: identity reu, Full re-clustering pipeline:     1. Delete ALL old MatchLinks (stale decisions f, re_run_full_pipeline(), run_clustering(), upload_events(), Handle human review decision: APPROVE (merge), REJECT, or DEFER.      APPROVE  →, submit_review() (+10 more)

### Community 2 - "Community 2"
Cohesion: 0.2
Nodes (6): run_matching(), MatchLink, EntityMatcher, _normalize_name(), Normalize business name for better fuzzy matching., SiameseMatcher

### Community 3 - "Community 3"
Cohesion: 0.15
Nodes (12): get_all_ubids(), get_ubid_events(), get_ubid_full_profile(), get_ubid_sources(), lookup_ubid(), Fetches all clustered business profiles., Search UBID profiles by business name (partial match)., Returns the raw department records inside a specific cluster. (+4 more)

### Community 4 - "Community 4"
Cohesion: 0.2
Nodes (7): evaluate_lifecycle(), get_lifecycle(), Trigger lifecycle evaluation for all businesses.     Returns status (ACTIVE/DOR, Get lifecycle status for a single UBID., LifecycleService, Determine if a business is ACTIVE, DORMANT, or CLOSED.         Uses survival an, Evaluate lifecycle for all UBID profiles and update database.

### Community 6 - "Community 6"
Cohesion: 0.22
Nodes (9): export_anomalies_csv(), export_anomalies_pdf(), export_entities_csv(), export_entities_pdf(), _html_wrapper(), Download all UBID profiles as a printable HTML report., Download all high-risk profiles and their anomalies as CSV., Download a styled anomaly risk report as printable HTML. (+1 more)

### Community 7 - "Community 7"
Cohesion: 0.22
Nodes (8): get_analytics_summary(), get_analytics_trends(), get_department_analytics(), Get summary statistics for all businesses., Cross-department data querying with multiple filters.     Returns businesses ma, Get analytics for a specific department., Get business registration and activity trends over time., run_analytics()

### Community 8 - "Community 8"
Cohesion: 0.28
Nodes (6): _ensure_seeded(), get_notifications(), get_unread_count(), push_notification(), Auto-generate notifications from real system state., Call this from other services to push a real-time notification.

### Community 9 - "Community 9"
Cohesion: 0.43
Nodes (7): BaseModel, AnalyticsQuerySchema, BusinessRecordSchema, EventAttachSchema, MatchLinkSchema, ReviewDecisionSchema, UBIDProfileSchema

### Community 10 - "Community 10"
Cohesion: 0.29
Nodes (6): get_anomalies(), get_anomalies_summary(), get_business_anomalies(), Fetch anomalies for RiskIntelligence panel.     Returns { stats: {total, high,, Get detailed anomalies for a specific business., Get summary statistics of all anomalies.

### Community 11 - "Community 11"
Cohesion: 0.29
Nodes (6): attach_event(), get_events_for_ubid(), get_orphaned_events(), Get all events for a specific UBID., Return all events not yet linked to a UBID.     Includes full details so the Rev, Attach an orphaned event to a UBID.     After attaching, updates the UBID profil

### Community 14 - "Community 14"
Cohesion: 0.5
Nodes (3): Expanding the ESLint configuration, React Compiler, React + Vite

## Knowledge Gaps
- **35 isolated node(s):** `Settings`, `Cross-department data querying with multiple filters.     Returns businesses ma`, `Get summary statistics for all businesses.`, `Get analytics for a specific department.`, `Get business registration and activity trends over time.` (+30 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **1 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `AuditLog` connect `Community 1` to `Community 11`?**
  _High betweenness centrality (0.036) - this node is a cross-community bridge._
- **Why does `Clusterer` connect `Community 1` to `Community 2`?**
  _High betweenness centrality (0.034) - this node is a cross-community bridge._
- **Why does `LifecycleService` connect `Community 4` to `Community 1`?**
  _High betweenness centrality (0.032) - this node is a cross-community bridge._
- **Are the 8 inferred relationships involving `Clusterer` (e.g. with `BusinessRecord` and `MatchLink`) actually correct?**
  _`Clusterer` has 8 INFERRED edges - model-reasoned connections that need verification._
- **Are the 6 inferred relationships involving `EntityMatcher` (e.g. with `BusinessRecord` and `MatchLink`) actually correct?**
  _`EntityMatcher` has 6 INFERRED edges - model-reasoned connections that need verification._
- **Are the 5 inferred relationships involving `LifecycleService` (e.g. with `UBIDProfile` and `BusinessRecord`) actually correct?**
  _`LifecycleService` has 5 INFERRED edges - model-reasoned connections that need verification._
- **Are the 5 inferred relationships involving `AuditLog` (e.g. with `Clusterer` and `evaluate_anomalies()`) actually correct?**
  _`AuditLog` has 5 INFERRED edges - model-reasoned connections that need verification._