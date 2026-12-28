"""Unit tests for ticket access policy."""

from app.models.ticket import Ticket
from app.models.user import User
from app.services.ticket_access import TicketAccessPolicy


def test_creator_can_access_ticket() -> None:
    user = User(id=1, name="A", email="a@example.com", role="agent")
    ticket = Ticket(
        id=10,
        title="t",
        description="d",
        priority="low",
        status="Open",
        created_by=1,
        assigned_to=None,
    )
    assert TicketAccessPolicy(user).can_access_ticket(ticket)


def test_other_user_denied() -> None:
    user = User(id=2, name="B", email="b@example.com", role="agent")
    ticket = Ticket(
        id=10,
        title="t",
        description="d",
        priority="low",
        status="Open",
        created_by=1,
        assigned_to=None,
    )
    assert not TicketAccessPolicy(user).can_access_ticket(ticket)


def test_admin_can_access_any() -> None:
    admin = User(id=3, name="C", email="c@example.com", role="admin")
    ticket = Ticket(
        id=10,
        title="t",
        description="d",
        priority="low",
        status="Open",
        created_by=1,
        assigned_to=None,
    )
    assert TicketAccessPolicy(admin).can_access_ticket(ticket)