"""Re-verify signed keyboard fallbacks and expose the current kiosk announcement."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import recheck
from domain.keyboard_access import Equivalent

router = APIRouter(tags=["Accessibility recheck"])


@router.post("/revisions/{revision}/commands/{intent}/{locale}/recheck", status_code=201)
def verify(revision: str, intent: str, locale: str, body: Equivalent,
           actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return recheck.verify(conn, revision, intent, locale, body, actor["username"])


@router.get("/revisions/{revision}/rechecks")
def history(revision: str, _actor=Depends(allow())):
    with transaction() as conn:
        return recheck.history(conn, revision)


@router.get("/revisions/{revision}/review")
def review(revision: str, _actor=Depends(allow())):
    with transaction() as conn:
        return recheck.review(conn, revision)


@router.get("/revisions/{revision}/announcement")
def announcement(revision: str, _actor=Depends(allow())):
    with transaction() as conn:
        return recheck.announcement(conn, revision)
