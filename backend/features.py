"""Runtime feature flags.

Single source of truth for "is this optional capability turned on in this
deployment?". Read from environment variables so an Ops team can flip a
flag by editing a ConfigMap / Secret / .env and restarting the pod — no
code change needed.

Today there is exactly one flag (AI Insights). Add new flags here as
small dedicated functions so callers stay declarative:

    if features.ai_insights_enabled():
        ...
"""

from __future__ import annotations

import os


def _truthy(val: str | None) -> bool:
    return (val or "").strip().lower() in ("1", "true", "yes", "on")


def _falsy(val: str | None) -> bool:
    return (val or "").strip().lower() in ("0", "false", "no", "off")


def ai_insights_enabled() -> bool:
    """AI Insights (LLM-powered analytics on the Reports page).

    Tri-state on env var ``AI_INSIGHTS_ENABLED``:

    - ``true``  : force-on. The endpoint will run even if EMERGENT_LLM_KEY
                  is missing (and will fail loudly at request time, which
                  is what an Ops team wants when they're debugging).
    - ``false`` : force-off. The endpoint returns 503 and the admin UI
                  hides the AI Insights surface entirely. Use this for
                  air-gapped on-prem deployments that must not call out.
    - unset / "auto" (default) : auto-detect — enabled iff the
                  ``EMERGENT_LLM_KEY`` env var is non-empty.
    """
    raw = os.environ.get("AI_INSIGHTS_ENABLED")
    if _truthy(raw):
        return True
    if _falsy(raw):
        return False
    return bool(os.environ.get("EMERGENT_LLM_KEY", "").strip())


def all_flags() -> dict:
    """Snapshot of every public flag, for the /api/system/features endpoint."""
    return {
        "ai_insights_enabled": ai_insights_enabled(),
    }
