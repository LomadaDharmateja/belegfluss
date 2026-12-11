"""The activity view (M9b, GDPR transparency): members see their organisation's audit events,
newest first. Only what the audit log holds: the action, when, and whether it was you, another
member or the system. IDs only, never content (ADR-0013, ADR-0038)."""

from collections.abc import Callable

from fastapi.testclient import TestClient

from tests.conftest import SignedInUser


def _activity(client: TestClient, user: SignedInUser, query: str = "") -> dict:  # type: ignore[type-arg]
    response = client.get(f"/orgs/{user.org_id}/activity{query}", headers=user.headers)
    assert response.status_code == 200, response.text
    return response.json()  # type: ignore[no-any-return]


def test_members_see_their_organisations_events_newest_first(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    user = sign_in()
    client.put(f"/orgs/{user.org_id}/retention", json={"months": 12}, headers=user.headers)
    events = _activity(client, user)["events"]
    assert [e["action"] for e in events[:2]] == ["retention.changed", "org.created"]
    assert {e["actor"] for e in events} == {"you"}
    assert set(events[0]) == {"action", "at", "actor", "target_id"}  # nothing else


def test_another_organisations_events_never_appear(
    client: TestClient, sign_in: Callable[[], SignedInUser]
) -> None:
    alice, bob = sign_in(), sign_in()
    client.put(f"/orgs/{bob.org_id}/retention", json={"months": 3}, headers=bob.headers)
    actions = [e["action"] for e in _activity(client, alice)["events"]]
    assert "retention.changed" not in actions


def test_the_list_comes_in_pages(client: TestClient, sign_in: Callable[[], SignedInUser]) -> None:
    user = sign_in()
    for months in (3, 6, 12, 24):
        client.put(f"/orgs/{user.org_id}/retention", json={"months": months}, headers=user.headers)
    first = _activity(client, user, "?limit=2")
    assert len(first["events"]) == 2 and first["next_before"] is not None
    rest = _activity(client, user, f"?limit=50&before={first['next_before']}")
    total = [e["at"] for e in first["events"] + rest["events"]]
    assert len(total) == 5 and total == sorted(total, reverse=True)  # 4 changes + org.created
    assert rest["next_before"] is None
