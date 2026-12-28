"""Assistant ticket tool authorization tests."""

import json

from app.assistant import tool_handlers
from app.models.ticket import Ticket


def test_get_ticket_denied_for_other_user(db_session, seed_users) -> None:
    alice, bob = seed_users
    ticket = Ticket(
        title="Private",
        description="Only alice",
        priority="low",
        status="Open",
        created_by=alice.id,
        assigned_to=None,
    )
    db_session.add(ticket)
    db_session.commit()
    db_session.refresh(ticket)

    raw = tool_handlers.get_ticket_details(db_session, bob.id, ticket.id)
    payload = json.loads(raw)
    assert payload.get("code") == "TICKET_ACCESS_DENIED"


def test_get_ticket_allowed_for_creator(db_session, seed_users) -> None:
    alice, _bob = seed_users
    ticket = Ticket(
        title="Mine",
        description="Alice ticket",
        priority="medium",
        status="Open",
        created_by=alice.id,
        assigned_to=None,
    )
    db_session.add(ticket)
    db_session.commit()
    db_session.refresh(ticket)

    raw = tool_handlers.get_ticket_details(db_session, alice.id, ticket.id)
    payload = json.loads(raw)
    assert payload["id"] == ticket.id