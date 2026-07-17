from uuid import UUID

from fastapi.testclient import TestClient


def test_grounded_question_returns_answer_and_existing_citations(
    client: TestClient, uploaded_analysis: tuple[UUID, str]
) -> None:
    analysis_id, token = uploaded_analysis

    response = client.post(
        f"/api/v1/analyses/{analysis_id}/questions",
        headers={"X-Analysis-Token": token},
        json={"question": "Когда мне должны вернуть депозит?"},
    )

    assert response.status_code == 200
    assert response.json()["supported"] is True
    assert response.json()["citations"][0]["source_id"] == "civil-lease-552"
    assert "депозит" in response.json()["answer"].casefold()


def test_unsupported_question_refuses_to_invent_an_answer(
    client: TestClient, uploaded_analysis: tuple[UUID, str]
) -> None:
    analysis_id, token = uploaded_analysis

    response = client.post(
        f"/api/v1/analyses/{analysis_id}/questions",
        headers={"X-Analysis-Token": token},
        json={"question": "Какие акции купить завтра?"},
    )

    assert response.status_code == 200
    assert response.json()["supported"] is False
    assert response.json()["citations"] == []
    assert "договор" in response.json()["answer"].casefold()


def test_negotiation_message_is_derived_from_selected_finding(
    client: TestClient, uploaded_analysis: tuple[UUID, str]
) -> None:
    analysis_id, token = uploaded_analysis
    findings = client.get(
        f"/api/v1/analyses/{analysis_id}/findings",
        headers={"X-Analysis-Token": token},
    ).json()

    response = client.post(
        f"/api/v1/analyses/{analysis_id}/negotiation",
        headers={"X-Analysis-Token": token},
        json={"finding_id": findings[0]["id"], "tone": "polite"},
    )

    assert response.status_code == 200
    assert "возвращается депозит" in response.json()["message"].casefold()
    assert response.json()["finding_id"] == findings[0]["id"]


def test_feedback_is_recorded_without_echoing_free_text(
    client: TestClient, uploaded_analysis: tuple[UUID, str]
) -> None:
    analysis_id, token = uploaded_analysis

    response = client.post(
        f"/api/v1/analyses/{analysis_id}/feedback",
        headers={"X-Analysis-Token": token},
        json={"rating": 4, "comment": "Понятный результат"},
    )

    assert response.status_code == 201
    assert response.json() == {"accepted": True}
