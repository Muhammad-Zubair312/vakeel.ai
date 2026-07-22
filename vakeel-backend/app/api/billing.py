"""Subscription management — implemented in Section 4 (API layer)."""

from fastapi import APIRouter

router = APIRouter(prefix="/billing", tags=["billing"])
