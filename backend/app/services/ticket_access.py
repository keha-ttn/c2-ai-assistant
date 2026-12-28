"""Ticket access checks for assistant and MCP tools."""

from __future__ import annotations

from app.core.exceptions import TicketAccessDeniedError
from app.models.ticket import Ticket
from app.models.user import User


class TicketAccessPolicy:
    """Server-side authorization for ticket reads and writes."""

    def __init__(self, user: User) -> None:
        self._user = user

    def can_access_ticket(self, ticket: Ticket) -> bool:
        """Return True when the user may view or act on this ticket."""
        if self._user.role == "admin":
            return True
        if ticket.created_by == self._user.id:
            return True
        if ticket.assigned_to is not None and ticket.assigned_to == self._user.id:
            return True
        return False

    def require_ticket_access(self, ticket: Ticket) -> None:
        """Raise TicketAccessDeniedError when access is not allowed."""
        if not self.can_access_ticket(ticket):
            raise TicketAccessDeniedError(
                detail="You are not authorized to access this ticket.",
                code="TICKET_ACCESS_DENIED",
            )