"""Integration test for the CourtListener API client, replayed from
hand-authored VCR cassettes (tests/fixtures/cassettes/) — no live
COURTLISTENER_API_TOKEN is available, so these cassettes were written by
hand rather than recorded against the real API. record_mode="none" means a
request that doesn't match what's on file fails loudly instead of hitting
the network, keeping this test offline and deterministic in CI ("record
once, replay in CI")."""

import pytest

from app.ingestion.courtlistener import CourtListenerClient

pytestmark = pytest.mark.integration


@pytest.fixture
def vcr_config():
    return {"cassette_library_dir": "tests/fixtures/cassettes", "record_mode": "none"}


@pytest.mark.vcr
async def test_get_opinion_parses_bia_precedent() -> None:
    async with CourtListenerClient() as client:
        opinion = await client.get_opinion(9061779)

    assert opinion.case_name == "Matter of A-B-"
    assert opinion.court == "bia"
    assert opinion.citation == "27 I&N Dec. 316"
    assert opinion.is_precedential is True


@pytest.mark.vcr
async def test_get_opinion_text_strips_html_when_no_plain_text() -> None:
    async with CourtListenerClient() as client:
        text = await client.get_opinion_text(9061780)

    assert "<" not in text
    assert "domestic violence" in text
