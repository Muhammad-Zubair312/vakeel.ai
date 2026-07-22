"""Citation management endpoints — implemented in Section 4 (API layer)."""

from fastapi import APIRouter

router = APIRouter(prefix="/citations", tags=["citations"])
