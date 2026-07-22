"""Integration test for /auth/* — signup, login, refresh (single-use
rotation), logout, forgot/reset password, and /me. Nothing here mocks the
agent; these endpoints don't touch it. Real Postgres via api_client's
db_session, real bcrypt hashing, FakeRedis for refresh/reset tokens."""

import pytest

from app.models.database import User

pytestmark = pytest.mark.integration


async def test_signup_creates_firm_and_user_and_returns_tokens(api_client) -> None:
    response = await api_client.post(
        "/auth/signup",
        json={"email": "new@newfirm.io", "password": "correct-horse-battery-staple", "name": "New Attorney", "firm_name": "New Firm LLP"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["expires_in"] > 0


async def test_signup_rejects_duplicate_email(api_client) -> None:
    payload = {"email": "dupe@firm.io", "password": "correct-horse-battery-staple", "name": "A", "firm_name": "Firm A"}
    first = await api_client.post("/auth/signup", json=payload)
    assert first.status_code == 201

    second = await api_client.post("/auth/signup", json=payload)
    assert second.status_code == 409


async def test_login_succeeds_with_correct_password(api_client, fake_user: User) -> None:
    response = await api_client.post(
        "/auth/login", json={"email": "attorney@testfirm.io", "password": "test-password-123"}
    )
    assert response.status_code == 200
    assert response.json()["access_token"]


async def test_login_rejects_wrong_password(api_client, fake_user: User) -> None:
    response = await api_client.post(
        "/auth/login", json={"email": "attorney@testfirm.io", "password": "wrong-password"}
    )
    assert response.status_code == 401


async def test_login_rejects_unknown_email(api_client) -> None:
    response = await api_client.post(
        "/auth/login", json={"email": "nobody@nowhere.io", "password": "whatever-123"}
    )
    assert response.status_code == 401


async def test_refresh_rotates_token_and_old_one_is_single_use(api_client, fake_user: User) -> None:
    login_response = await api_client.post(
        "/auth/login", json={"email": "attorney@testfirm.io", "password": "test-password-123"}
    )
    old_refresh_token = login_response.json()["refresh_token"]

    first_refresh = await api_client.post("/auth/refresh", json={"refresh_token": old_refresh_token})
    assert first_refresh.status_code == 200
    new_refresh_token = first_refresh.json()["refresh_token"]
    assert new_refresh_token != old_refresh_token

    reuse_attempt = await api_client.post("/auth/refresh", json={"refresh_token": old_refresh_token})
    assert reuse_attempt.status_code == 401

    second_refresh = await api_client.post("/auth/refresh", json={"refresh_token": new_refresh_token})
    assert second_refresh.status_code == 200


async def test_refresh_rejects_unknown_token(api_client) -> None:
    response = await api_client.post("/auth/refresh", json={"refresh_token": "not-a-real-token"})
    assert response.status_code == 401


async def test_logout_invalidates_refresh_token(api_client, fake_user: User) -> None:
    login_response = await api_client.post(
        "/auth/login", json={"email": "attorney@testfirm.io", "password": "test-password-123"}
    )
    refresh_token = login_response.json()["refresh_token"]

    logout_response = await api_client.post("/auth/logout", json={"refresh_token": refresh_token})
    assert logout_response.status_code == 200

    refresh_after_logout = await api_client.post("/auth/refresh", json={"refresh_token": refresh_token})
    assert refresh_after_logout.status_code == 401


async def test_logout_revokes_the_access_token_used_to_call_it(api_client, fake_user: User) -> None:
    login_response = await api_client.post(
        "/auth/login", json={"email": "attorney@testfirm.io", "password": "test-password-123"}
    )
    tokens = login_response.json()
    access_token = tokens["access_token"]

    # Sanity check: the token works before logout.
    me_before = await api_client.get("/auth/me", headers={"Authorization": f"Bearer {access_token}"})
    assert me_before.status_code == 200

    logout_response = await api_client.post(
        "/auth/logout",
        json={"refresh_token": tokens["refresh_token"]},
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert logout_response.status_code == 200

    # Same access token, still unexpired — must now be rejected via the
    # Redis revocation list, not just naturally time out.
    me_after = await api_client.get("/auth/me", headers={"Authorization": f"Bearer {access_token}"})
    assert me_after.status_code == 401


async def test_forgot_password_returns_same_message_regardless_of_email_existing(api_client, fake_user: User) -> None:
    known = await api_client.post("/auth/forgot", json={"email": "attorney@testfirm.io"})
    unknown = await api_client.post("/auth/forgot", json={"email": "nobody@nowhere.io"})

    assert known.status_code == 200
    assert unknown.status_code == 200
    assert known.json()["message"] == unknown.json()["message"]


async def test_reset_password_then_login_with_new_password(api_client, fake_user: User, mock_redis) -> None:
    await api_client.post("/auth/forgot", json={"email": "attorney@testfirm.io"})

    # FakeRedis has no key-listing API, and the token itself is only ever
    # logged (see auth.py's module docstring — no email delivery is wired
    # up); read the token directly out of FakeRedis's in-memory store, the
    # same way a real test harness would intercept the "sent" email.
    [reset_key] = [k for k in mock_redis._kv if k.startswith("reset_token:")]
    reset_token = reset_key.split(":", 1)[1]

    reset_response = await api_client.post(
        "/auth/reset", json={"token": reset_token, "new_password": "brand-new-password-456"}
    )
    assert reset_response.status_code == 200

    old_password_login = await api_client.post(
        "/auth/login", json={"email": "attorney@testfirm.io", "password": "test-password-123"}
    )
    assert old_password_login.status_code == 401

    new_password_login = await api_client.post(
        "/auth/login", json={"email": "attorney@testfirm.io", "password": "brand-new-password-456"}
    )
    assert new_password_login.status_code == 200


async def test_reset_password_rejects_unknown_token(api_client) -> None:
    response = await api_client.post("/auth/reset", json={"token": "not-a-real-token", "new_password": "whatever-123"})
    assert response.status_code == 400


async def test_me_returns_current_user_and_firm(api_client, fake_jwt: str, fake_user: User) -> None:
    response = await api_client.get("/auth/me", headers={"Authorization": f"Bearer {fake_jwt}"})

    assert response.status_code == 200
    body = response.json()
    assert body["user"]["email"] == "attorney@testfirm.io"
    assert body["firm"]["name"] == "Test Immigration Law"


async def test_me_requires_auth(api_client) -> None:
    response = await api_client.get("/auth/me")
    assert response.status_code == 401
