"""Build structured quick-reply options for the chat UI."""

from __future__ import annotations

from typing import Any


def confirm_yes_no() -> list[dict[str, str]]:
    return [
        {"label": "Yes, confirm", "message": "yes"},
        {"label": "No, cancel", "message": "no"},
    ]


def duplicate_ticket_choices(tickets: list[dict[str, Any]]) -> list[dict[str, str]]:
    options: list[dict[str, str]] = []
    for ticket in tickets[:3]:
        ticket_id = int(ticket["id"])
        title = str(ticket.get("title", "Ticket"))[:48]
        options.append(
            {
                "label": f"#{ticket_id} — {title}",
                "message": f"Add a comment to ticket #{ticket_id}",
            },
        )
    options.append(
        {
            "label": "Create a new ticket",
            "message": "Please create a new ticket for this issue.",
        },
    )
    return options


def attach_quick_replies(
    payload: dict[str, Any],
    quick_replies: list[dict[str, str]],
) -> dict[str, Any]:
    metadata = dict(payload.get("metadata") or {})
    metadata["quick_replies"] = quick_replies
    return {**payload, "metadata": metadata}