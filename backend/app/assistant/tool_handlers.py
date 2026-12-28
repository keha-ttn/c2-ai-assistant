"""Authorized ticket operations used by the assistant and MCP server."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from app.core.exceptions import (
    AppError,
    BusinessValidationError,
    InvalidStatusTransitionError,
    TicketAccessDeniedError,
    TicketNotFoundError,
)
from app.models.ticket import Ticket
from app.models.user import User
from app.repositories.comment_repository import CommentRepository
from app.repositories.ticket_repository import TicketRepository
from app.repositories.user_repository import UserRepository
from app.schemas.comment import CommentCreate
from app.schemas.ticket import Priority, TicketCreate, TicketFilters, TicketStatus
from app.services.comment_service import CommentService
from app.services.ticket_access import TicketAccessPolicy
from app.services.ticket_service import TicketService


def _require_user(db: Session, user_id: int) -> User:
    users = UserRepository(db)
    user = users.get_by_id(user_id)
    if user is None:
        raise BusinessValidationError(
            detail=f"Unknown user id: {user_id}",
            code="UNKNOWN_USER",
        )
    return user


def _ticket_services(db: Session) -> tuple[TicketService, CommentService]:
    ticket_repo = TicketRepository(db)
    user_repo = UserRepository(db)
    comment_repo = CommentRepository(db)
    ticket_service = TicketService(ticket_repo, user_repo, db)
    comment_service = CommentService(comment_repo, ticket_repo, user_repo, db)
    return ticket_service, comment_service


def _ticket_payload(
    ticket: Ticket,
    *,
    include_comments: bool = False,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "id": ticket.id,
        "title": ticket.title,
        "description": ticket.description,
        "priority": ticket.priority,
        "status": ticket.status,
        "created_by": ticket.created_by,
        "assigned_to": ticket.assigned_to,
        "created_at": ticket.created_at.isoformat() if ticket.created_at else None,
        "updated_at": ticket.updated_at.isoformat() if ticket.updated_at else None,
    }
    if include_comments:
        payload["comments"] = [
            {
                "id": c.id,
                "message": c.message,
                "created_by": c.created_by,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in ticket.comments
        ]
    return payload


def get_ticket_details(db: Session, user_id: int, ticket_id: int) -> str:
    """Return live ticket JSON or an error message."""
    try:
        user = _require_user(db, user_id)
        tickets, _comments = _ticket_services(db)
        ticket = tickets.get(ticket_id)
        TicketAccessPolicy(user).require_ticket_access(ticket)
        return json.dumps(_ticket_payload(ticket, include_comments=True))
    except AppError as exc:
        return json.dumps({"error": exc.detail, "code": exc.code})
    except Exception as exc:  # noqa: BLE001 — surface to assistant, not HTTP
        return json.dumps({"error": str(exc), "code": "TOOL_ERROR"})


def search_tickets(db: Session, user_id: int, query: str) -> str:
    """Search tickets visible to the caller."""
    try:
        user = _require_user(db, user_id)
        policy = TicketAccessPolicy(user)
        tickets, _comments = _ticket_services(db)
        filters = TicketFilters(q=query.strip() or None)
        items, total = tickets.list(filters, skip=0, limit=20)
        visible = [t for t in items if policy.can_access_ticket(t)]
        return json.dumps(
            {
                "total_matched": total,
                "visible_count": len(visible),
                "tickets": [_ticket_payload(t) for t in visible],
            }
        )
    except AppError as exc:
        return json.dumps({"error": exc.detail, "code": exc.code})
    except Exception as exc:  # noqa: BLE001
        return json.dumps({"error": str(exc), "code": "TOOL_ERROR"})


def create_ticket(
    db: Session,
    user_id: int,
    title: str,
    description: str,
    priority: str,
) -> str:
    """Create a ticket for the authenticated user."""
    try:
        tickets, _comments = _ticket_services(db)
        try:
            priority_enum = Priority(priority.lower())
        except ValueError as exc:
            raise BusinessValidationError(
                detail=f"Invalid priority: {priority}",
                code="INVALID_PRIORITY",
                field="priority",
            ) from exc
        body = TicketCreate(
            title=title,
            description=description,
            priority=priority_enum,
            assigned_to=None,
        )
        ticket = tickets.create(body, created_by=user_id)
        return json.dumps({"created": True, "ticket": _ticket_payload(ticket)})
    except AppError as exc:
        return json.dumps({"error": exc.detail, "code": exc.code})
    except Exception as exc:  # noqa: BLE001
        return json.dumps({"error": str(exc), "code": "TOOL_ERROR"})


def add_ticket_comment(
    db: Session,
    user_id: int,
    ticket_id: int,
    comment: str,
) -> str:
    """Add a comment when the caller may access the ticket."""
    try:
        user = _require_user(db, user_id)
        tickets, comments = _ticket_services(db)
        ticket = tickets.get(ticket_id)
        TicketAccessPolicy(user).require_ticket_access(ticket)
        created = comments.add_comment(
            ticket_id,
            CommentCreate(message=comment),
            created_by=user_id,
        )
        return json.dumps(
            {
                "comment_id": created.id,
                "ticket_id": ticket_id,
                "message": created.message,
            }
        )
    except AppError as exc:
        return json.dumps({"error": exc.detail, "code": exc.code})
    except Exception as exc:  # noqa: BLE001
        return json.dumps({"error": str(exc), "code": "TOOL_ERROR"})


def update_ticket_status(
    db: Session,
    user_id: int,
    ticket_id: int,
    status: str,
) -> str:
    """Transition ticket status when allowed."""
    try:
        user = _require_user(db, user_id)
        tickets, _comments = _ticket_services(db)
        ticket = tickets.get(ticket_id)
        TicketAccessPolicy(user).require_ticket_access(ticket)
        try:
            status_enum = TicketStatus(status)
        except ValueError as exc:
            raise BusinessValidationError(
                detail=f"Invalid status: {status}",
                code="INVALID_STATUS",
                field="status",
            ) from exc
        updated = tickets.transition_status(ticket_id, status_enum)
        return json.dumps({"updated": True, "ticket": _ticket_payload(updated)})
    except (
        InvalidStatusTransitionError,
        TicketNotFoundError,
        TicketAccessDeniedError,
    ) as exc:
        return json.dumps({"error": exc.detail, "code": exc.code})
    except AppError as exc:
        return json.dumps({"error": exc.detail, "code": exc.code})
    except Exception as exc:  # noqa: BLE001
        return json.dumps({"error": str(exc), "code": "TOOL_ERROR"})