"""Hands out the stored results of the evaluation. The API cannot change them; own experiments are kept apart from them."""

from __future__ import annotations

from functools import lru_cache

from fastapi import APIRouter

from ..research.results import fingerprint, read_results
from .guard import Viewer

router = APIRouter()


@lru_cache(maxsize=1)
def _answer() -> dict:
    """Results come with the code, so they cannot change while the API is running."""
    results = read_results()
    if results is None:
        return {"state": "pending"}
    shown = {k: results[k] for k in ("setup", "hypotheses", "summary", "timing")}
    shown["setup"] = {k: v for k, v in shown["setup"].items() if k != "config"}
    return {"state": "current" if results["fingerprint"] == fingerprint() else "outdated", **shown}


@router.get("/research", tags=["research"])
def research(_: Viewer) -> dict:
    """What was measured, how, and what came out. "pending" means that nothing has been measured."""
    return _answer()
