import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_register_login_me_logout_flow(client: AsyncClient):
    # Register new student
    reg = await client.post(
        "/api/auth/register",
        json={
            "name": "Alice Learner",
            "email": "alice@example.com",
            "password": "StrongPassword123!",
            "preferred_learning_mode": "scratch",
        },
    )
    assert reg.status_code == 201
    data = reg.json()
    assert data["email"] == "alice@example.com"
    assert data["role"] == "student"

    # /me works via HTTP-only cookie
    me = await client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"

    # Switch learning mode
    pref = await client.patch("/api/auth/preferences", json={"preferred_learning_mode": "revision"})
    assert pref.status_code == 200
    assert pref.json()["preferred_learning_mode"] == "revision"

    # Logout clears cookie
    out = await client.post("/api/auth/logout")
    assert out.status_code == 204
    me_after = await client.get("/api/auth/me")
    assert me_after.status_code == 401

    # Login again
    login = await client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "StrongPassword123!"},
    )
    assert login.status_code == 200
    assert login.json()["preferred_learning_mode"] == "revision"


@pytest.mark.asyncio
async def test_student_cannot_edit_curriculum(client: AsyncClient):
    await client.post(
        "/api/auth/login",
        json={"email": "student@learnos.dev", "password": "Student123!"},
    )
    resp = await client.post(
        "/api/subjects",
        json={
            "name": "Unauthorized Subject",
            "slug": "unauth-subj",
            "category": "OS",
        },
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_student_progress_isolation(client: AsyncClient):
    # Student 1 marks a topic complete
    await client.post(
        "/api/auth/login",
        json={"email": "student@learnos.dev", "password": "Student123!"},
    )
    topics = (await client.get("/api/topics")).json()
    assert len(topics) > 0
    topic_id = topics[0]["id"]

    comp = await client.post(f"/api/progress/topics/{topic_id}/complete")
    assert comp.status_code == 200
    assert comp.json()["status"] == "completed"

    # Register Student 2 — should see topic as not_started
    await client.post(
        "/api/auth/register",
        json={
            "name": "Bob Learner",
            "email": "bob@example.com",
            "password": "StrongPassword123!",
        },
    )
    bob_prog = (await client.get(f"/api/progress/topics/{topic_id}")).json()
    assert bob_prog["status"] == "not_started"

