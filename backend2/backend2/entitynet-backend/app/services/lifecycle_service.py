"""
EntityNet Lifecycle Service
============================
Evaluates whether a business entity is ACTIVE, DORMANT, CLOSED, or
INSUFFICIENT_TEMPORAL_DATA.

IMPORTANT: This dataset contains NO date/status/filing columns.
  - We NEVER fabricate lifecycle predictions from `created_at` alone.
  - If no real events exist for a UBID, we return INSUFFICIENT_TEMPORAL_DATA.
  - Only when the Event table carries real filing data can we produce
    meaningful status and confidence values.
"""

import logging
from datetime import datetime, timedelta
from typing import Any, Dict

from sqlalchemy.orm import Session

from app.models.database import BusinessRecord, Event, UBIDProfile

logger = logging.getLogger(__name__)

_ACTIVE_DAYS   = 90    # inactive ≤ 90 days  → ACTIVE
_DORMANT_DAYS  = 365   # inactive ≤ 365 days → DORMANT, else CLOSED


class LifecycleService:
    def __init__(self, db: Session):
        self.db = db

    # ------------------------------------------------------------------ #
    # Single entity                                                        #
    # ------------------------------------------------------------------ #

    def evaluate_business_lifecycle(self, ubid: str) -> Dict[str, Any]:
        """
        Return lifecycle status for a single UBID.

        Returns INSUFFICIENT_TEMPORAL_DATA when no real event data exists
        (i.e. the dataset has no date/status/filing columns).
        """
        profile = self.db.query(UBIDProfile).filter(UBIDProfile.ubid == ubid).first()
        if not profile:
            return {"error": "UBID not found"}

        # Real events (filings, inspections, payments) — the only valid signal
        events = (
            self.db.query(Event)
            .filter(Event.ubid == ubid, Event.event_date.isnot(None))
            .order_by(Event.event_date.desc())
            .all()
        )

        if not events:
            # No temporal data — do NOT fabricate from created_at
            return self._insufficient(ubid, profile)

        # We have real events — compute lifecycle
        last_event_date: datetime = events[0].event_date
        days_inactive = (datetime.utcnow() - last_event_date).days

        one_year_ago = datetime.utcnow() - timedelta(days=365)
        recent_events = [e for e in events if e.event_date >= one_year_ago]
        event_count_12m = len(recent_events)

        if days_inactive <= _ACTIVE_DAYS and event_count_12m >= 1:
            status     = "ACTIVE"
            confidence = min(0.90 + (event_count_12m / 20), 0.99)
            reason     = (
                f"Active within {days_inactive} days; "
                f"{event_count_12m} events in last 12 months."
            )
        elif days_inactive <= _ACTIVE_DAYS:
            status     = "ACTIVE"
            confidence = 0.70
            reason     = f"Last event {days_inactive} days ago; moderate activity."
        elif days_inactive <= _DORMANT_DAYS:
            status     = "DORMANT"
            confidence = 0.80
            reason     = f"No activity for {days_inactive} days (< 1 year)."
        else:
            status     = "CLOSED"
            confidence = 0.85
            reason     = f"No activity for {days_inactive} days (> 1 year)."

        # Override: active label but zero recent filings
        if status == "ACTIVE" and event_count_12m == 0 and days_inactive > 60:
            status     = "DORMANT"
            confidence = 0.75
            reason     = "No filings in last 12 months despite registration."

        return {
            "ubid":              ubid,
            "status":            status,
            "confidence":        round(confidence, 2),
            "days_inactive":     days_inactive,
            "last_activity_date": last_event_date.isoformat(),
            "event_count_12m":   event_count_12m,
            "reason":            reason,
        }

    # ------------------------------------------------------------------ #
    # Batch evaluation                                                     #
    # ------------------------------------------------------------------ #

    def evaluate_all_lifecycles(self) -> list:
        """Evaluate lifecycle for every UBID profile and update DB status."""
        profiles = self.db.query(UBIDProfile).all()
        results  = []

        for profile in profiles:
            result = self.evaluate_business_lifecycle(profile.ubid)
            if "error" not in result:
                profile.status = result["status"]
        self.db.commit()

        return [self.evaluate_business_lifecycle(p.ubid) for p in profiles]

    # ------------------------------------------------------------------ #
    # Internal helpers                                                     #
    # ------------------------------------------------------------------ #

    def _insufficient(self, ubid: str, profile: UBIDProfile) -> Dict[str, Any]:
        """Return a clean INSUFFICIENT_TEMPORAL_DATA response."""
        return {
            "ubid":               ubid,
            "status":             "INSUFFICIENT_TEMPORAL_DATA",
            "confidence":         0.0,
            "days_inactive":      None,
            "last_activity_date": None,
            "event_count_12m":    0,
            "reason": (
                "This dataset contains no date, status, or filing columns. "
                "Lifecycle analysis requires real temporal event data. "
                "Load an events file to enable this module."
            ),
        }