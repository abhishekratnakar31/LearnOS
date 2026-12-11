import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_admin_curriculum_crud_and_cycle_rejection(client: AsyncClient):
    login = await client.post(
        "/api/auth/login",
        json={"email": "admin@learnos.dev", "password": "Admin123!"},
    )
    assert login.status_code == 200

    # Create subject
    subj = await client.post(
        "/api/subjects",
        json={
            "name": "Distributed Systems",
            "slug": "distributed-systems-test",
            "description": "Consensus and replication",
            "category": "System Design",
            "is_published": True,
        },
    )
    assert subj.status_code == 201
    subj_id = subj.json()["id"]

    # Create module
    mod = await client.post(
        "/api/modules",
        json={"subject_id": subj_id, "name": "Consensus", "position": 1},
    )
    assert mod.status_code == 201
    mod_id = mod.json()["id"]

    # Create 2 topics
    t1 = (
        await client.post(
            "/api/topics",
            json={"module_id": mod_id, "name": "Logical Clocks", "slug": "logical-clocks", "is_published": True},
        )
    ).json()
    t2 = (
        await client.post(
            "/api/topics",
            json={
                "module_id": mod_id,
                "name": "Raft Consensus",
                "slug": "raft-consensus",
                "is_published": True,
                "prerequisite_ids": [t1["id"]],
            },
        )
    ).json()
    assert len(t2["prerequisites"]) == 1

    # Circular prerequisite t1 -> t2 -> t1 must be rejected
    cyc = await client.post(
        f"/api/topics/{t1['id']}/prerequisites",
        json={"prerequisite_ids": [t2["id"]]},
    )
    assert cyc.status_code == 400


@pytest.mark.asyncio
async def test_practice_and_assessment_no_answer_leakage(client: AsyncClient):
    await client.post(
        "/api/auth/login",
        json={"email": "student@learnos.dev", "password": "Student123!"},
    )

    # Fetch Linear Regression topic
    lr_topic = (await client.get("/api/topics/linear-regression")).json()
    topic_id = lr_topic["id"]

    # Questions must NOT expose is_correct or explanation before submission
    q_resp = await client.get(f"/api/topics/{topic_id}/questions")
    assert q_resp.status_code == 200
    questions = q_resp.json()
    assert len(questions) >= 1
    for q in questions:
        assert "explanation" not in q
        for opt in q["options"]:
            assert "is_correct" not in opt

    # Submit practice attempt
    first_q = questions[0]
    chosen_opt_id = first_q["options"][0]["id"]
    attempt = await client.post(
        f"/api/questions/{first_q['id']}/attempt",
        json={"selected_option_id": chosen_opt_id},
    )
    assert attempt.status_code == 200
    att_data = attempt.json()
    assert "is_correct" in att_data
    assert "explanation" in att_data

    # Assessment flow
    assessments = (await client.get("/api/assessments")).json()
    assert len(assessments) >= 1
    assess_id = assessments[0]["id"]

    detail = (await client.get(f"/api/assessments/{assess_id}")).json()
    for q in detail["questions"]:
        assert "explanation" not in q
        for opt in q["options"]:
            assert "is_correct" not in opt

    start = (await client.post(f"/api/assessments/{assess_id}/start")).json()
    answers = {str(q["id"]): q["options"][0]["id"] for q in detail["questions"]}
    submit = await client.post(
        f"/api/assessments/{assess_id}/submit",
        json={"attempt_id": start["attempt_id"], "answers": answers},
    )
    assert submit.status_code == 200
    res = submit.json()
    assert res["max_score"] > 0
    assert len(res["review"]) == len(detail["questions"])

