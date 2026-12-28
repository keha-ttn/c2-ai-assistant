"""stdio MCP server for support-ticket tools (assessment)."""

from __future__ import annotations

import os

from mcp.server.fastmcp import FastMCP  # type: ignore[attr-defined]

from app.assistant import tool_handlers as handlers
from app.db.session import SessionLocal

mcp = FastMCP("support-ticket-assistant")


def _acting_user_id() -> int:
    raw = os.environ.get("MCP_USER_ID", "").strip()
    if not raw:
        msg = "MCP_USER_ID environment variable is required"
        raise RuntimeError(msg)
    return int(raw)


@mcp.tool()
def get_ticket_details(ticket_id: int) -> str:
    """Return live ticket details and comments for the authenticated user."""
    with SessionLocal() as db:
        return handlers.get_ticket_details(db, _acting_user_id(), ticket_id)


@mcp.tool()
def search_tickets(query: str) -> str:
    """Search tickets the authenticated user is allowed to see."""
    with SessionLocal() as db:
        return handlers.search_tickets(db, _acting_user_id(), query)


@mcp.tool()
def create_ticket(title: str, description: str, priority: str) -> str:
    """Create a support ticket (caller must confirm with end user first)."""
    with SessionLocal() as db:
        return handlers.create_ticket(
            db,
            _acting_user_id(),
            title,
            description,
            priority,
        )


@mcp.tool()
def add_ticket_comment(ticket_id: int, comment: str) -> str:
    """Add a comment to a ticket the user may access."""
    with SessionLocal() as db:
        return handlers.add_ticket_comment(
            db,
            _acting_user_id(),
            ticket_id,
            comment,
        )


@mcp.tool()
def update_ticket_status(ticket_id: int, status: str) -> str:
    """Update ticket status following application transition rules."""
    with SessionLocal() as db:
        return handlers.update_ticket_status(
            db,
            _acting_user_id(),
            ticket_id,
            status,
        )


def main() -> None:
    """Run the MCP server over stdio."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()