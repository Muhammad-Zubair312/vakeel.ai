"""GET /history — implemented in Section 4 (API layer)."""

from fastapi import APIRouter

router = APIRouter(prefix="/history", tags=["history"])
