"""LangGraph workflow for RAG, MCP-style tools, and confirmations."""

from __future__ import annotations

import json
import re
from typing import Any

from langgraph.graph import END, StateGraph
from sqlalchemy.orm import Session

from app.assistant import tool_handlers
from app.assistant.gemini_client import GeminiClient
from app.assistant.prompts import RAG_ANSWER_PROMPT, SYSTEM_INSTRUCTION
from app.assistant.quick_replies import (
    attach_quick_replies,
    confirm_yes_no,
    duplicate_ticket_choices,
)
from app.assistant.routing import (
    AssistantRoute,
    classify_message,
    extract_ticket_id,
    is_affirmative,
    is_negative,
)
from app.assistant.state import AgentState
from app.rag.retrieve import retrieve_context


def _format_history(messages: list[dict[str, str]]) -> str:
    lines: list[str] = []
    for item in messages:
        lines.append(f"{item['role']}: {item['content']}")
    return "\n".join(lines)


def build_assistant_graph(
    db: Session,
    gemini: GeminiClient,
    *,
    tools_enabled: bool = True,
) -> Any:
    """Compile the assistant LangGraph for one request (db session scoped)."""

    def route_node(state: AgentState) -> AgentState:
        pending = state.get("pending_action")
        route = classify_message(
            state["user_message"],
            has_pending=pending is not None,
        )
        return {**state, "route": route, "sources": [], "metadata": {}}

    def confirm_node(state: AgentState) -> AgentState:
        pending = state.get("pending_action") or {}
        text = state["user_message"]
        if is_negative(text):
            return {
                **state,
                "reply": (
                    "Understood — I have cancelled that action. "
                    "How else can I help?"
                ),
                "pending_action": None,
            }
        if not is_affirmative(text):
            return attach_quick_replies(
                {
                    **state,
                    "reply": (
                        "Please reply **yes** to confirm or **no** to cancel "
                        "the pending action."
                    ),
                },
                confirm_yes_no(),
            )
        action_type = pending.get("type")
        if action_type == "create_ticket" and tools_enabled:
            result = tool_handlers.create_ticket(
                db,
                state["user_id"],
                str(pending["title"]),
                str(pending["description"]),
                str(pending["priority"]),
            )
            payload = json.loads(result)
            if "error" in payload:
                return {
                    **state,
                    "reply": f"I could not create the ticket: {payload['error']}",
                    "pending_action": None,
                    "tool_result": result,
                }
            ticket = payload.get("ticket", {})
            return {
                **state,
                "reply": (
                    f"Ticket #{ticket.get('id')} has been created with status "
                    f"{ticket.get('status')} and priority {ticket.get('priority')}."
                ),
                "pending_action": None,
                "tool_result": result,
            }
        if action_type == "update_status" and tools_enabled:
            result = tool_handlers.update_ticket_status(
                db,
                state["user_id"],
                int(pending["ticket_id"]),
                str(pending["status"]),
            )
            payload = json.loads(result)
            if "error" in payload:
                return {
                    **state,
                    "reply": f"I could not update the ticket: {payload['error']}",
                    "pending_action": None,
                    "tool_result": result,
                }
            ticket = payload.get("ticket", {})
            return {
                **state,
                "reply": f"Ticket #{ticket.get('id')} is now {ticket.get('status')}.",
                "pending_action": None,
                "tool_result": result,
            }
        return {
            **state,
            "reply": (
                "I no longer have a valid pending action. "
                "Please describe what you need."
            ),
            "pending_action": None,
        }

    def rag_node(state: AgentState) -> AgentState:
        retrieval = retrieve_context(state["user_message"])
        if retrieval.abstain:
            reply = (
                "I could not find relevant information in the support knowledge base "
                "for that question. I do not want to guess — please rephrase "
                "or contact "
                "support for live help."
            )
            return {
                **state,
                "rag_chunks": [],
                "abstain_rag": True,
                "reply": reply,
                "sources": [],
            }
        context_parts: list[str] = []
        sources: list[str] = []
        for chunk in retrieval.chunks:
            sources.append(chunk.source)
            context_parts.append(
                f"Source: {chunk.source} ({chunk.heading})\n{chunk.text}"
            )
        context = "\n\n---\n\n".join(context_parts)
        prompt = RAG_ANSWER_PROMPT.format(
            context=context,
            question=state["user_message"],
        )
        summary = state.get("history_summary") or ""
        if summary:
            prompt = f"Conversation summary:\n{summary}\n\n{prompt}"
        answer = gemini.generate(prompt, system_instruction=SYSTEM_INSTRUCTION)
        return {
            **state,
            "rag_chunks": retrieval.chunks,
            "abstain_rag": False,
            "reply": answer,
            "sources": list(dict.fromkeys(sources)),
        }

    def mcp_write_node(state: AgentState) -> AgentState:
        if not tools_enabled:
            return {
                **state,
                "reply": (
                    "Ticket tools are temporarily unavailable. "
                    "Please try again later or use the ticket UI directly."
                ),
                "tool_error": "tools_disabled",
            }
        text = state["user_message"]
        lower = text.lower()
        if "comment" in lower:
            ticket_id = extract_ticket_id(text)
            if ticket_id is None:
                return {
                    **state,
                    "reply": (
                        "Which ticket should I add the comment to? "
                        "Please provide the ticket number."
                    ),
                }
            comment = text
            if "comment" in lower:
                parts = re.split(r"\bcomment\b", text, maxsplit=1, flags=re.I)
                if len(parts) > 1 and parts[1].strip():
                    comment = parts[1].strip(" :.-")
            result = tool_handlers.add_ticket_comment(
                db,
                state["user_id"],
                ticket_id,
                comment,
            )
            payload = json.loads(result)
            if "error" in payload:
                return {**state, "reply": payload["error"], "tool_result": result}
            return {
                **state,
                "reply": f"Your comment was added to ticket #{ticket_id}.",
                "tool_result": result,
            }

        if re.search(r"\b(cancel|close)\b", lower):
            ticket_id = extract_ticket_id(text)
            if ticket_id is None:
                return {
                    **state,
                    "reply": (
                        "Which ticket should I close or cancel? "
                        "Share the ticket number."
                    ),
                }
            target_status = "Cancelled" if "cancel" in lower else "Closed"
            pending = {
                "type": "update_status",
                "ticket_id": ticket_id,
                "status": target_status,
            }
            return attach_quick_replies(
                {
                    **state,
                    "pending_action": pending,
                    "reply": (
                        f"Please confirm you want to set ticket #{ticket_id} "
                        f"to {target_status}. "
                        "Reply yes to proceed or no to cancel."
                    ),
                },
                confirm_yes_no(),
            )

        # Create ticket flow
        title = "Support request"
        description = text
        priority = "medium"
        if "login" in lower or "all users" in lower or "outage" in lower:
            priority = "high"
        if "all users" in lower or "everyone" in lower:
            priority = "high"

        dup_query = "login" if "login" in lower else text[:80]
        search_raw = tool_handlers.search_tickets(db, state["user_id"], dup_query)
        search_payload = json.loads(search_raw)
        existing = search_payload.get("tickets") or []
        if existing and re.search(r"\bcreate\b", lower):
            titles = ", ".join(f"#{t['id']}: {t['title']}" for t in existing[:3])
            return attach_quick_replies(
                {
                    **state,
                    "reply": (
                        f"I found possible existing tickets: {titles}. "
                        "You can pick an option below, add a comment to one of "
                        "these, or create a new ticket."
                    ),
                    "tool_result": search_raw,
                },
                duplicate_ticket_choices(existing),
            )

        pending = {
            "type": "create_ticket",
            "title": title[:255],
            "description": description,
            "priority": priority,
        }
        return attach_quick_replies(
            {
                **state,
                "pending_action": pending,
                "reply": (
                    f"I can create a ticket with priority **{priority}**.\n\n"
                    f"**Title:** {title}\n**Description:** {description}\n\n"
                    "Reply **yes** to create it or **no** to cancel."
                ),
            },
            confirm_yes_no(),
        )

    def mcp_read_node(state: AgentState) -> AgentState:
        if not tools_enabled:
            return {
                **state,
                "reply": (
                    "I cannot reach live ticket data right now. Please try again later."
                ),
                "tool_error": "tools_disabled",
            }
        ticket_id = extract_ticket_id(state["user_message"])
        if ticket_id is not None:
            result = tool_handlers.get_ticket_details(
                db,
                state["user_id"],
                ticket_id,
            )
        else:
            query = state["user_message"]
            result = tool_handlers.search_tickets(db, state["user_id"], query)
        payload = json.loads(result)
        if "error" in payload:
            return {**state, "reply": payload["error"], "tool_result": result}
        summary = state.get("history_summary") or ""
        hist = _format_history(state.get("recent_messages") or [])
        prompt = (
            f"Conversation summary:\n{summary}\n\nRecent messages:\n{hist}\n\n"
            f"Live ticket tool JSON:\n{result}\n\n"
            f"User question: {state['user_message']}\n\n"
            "Answer using only the tool JSON for ticket facts."
        )
        answer = gemini.generate(prompt, system_instruction=SYSTEM_INSTRUCTION)
        return {**state, "reply": answer, "tool_result": result}

    def pick_next(state: AgentState) -> str:
        route = state.get("route", AssistantRoute.RAG)
        if route == AssistantRoute.CONFIRM:
            return "confirm"
        if route == AssistantRoute.MCP_WRITE:
            return "mcp_write"
        if route == AssistantRoute.MCP_READ:
            return "mcp_read"
        return "rag"

    graph = StateGraph(AgentState)
    graph.add_node("route", route_node)
    graph.add_node("confirm", confirm_node)
    graph.add_node("rag", rag_node)
    graph.add_node("mcp_read", mcp_read_node)
    graph.add_node("mcp_write", mcp_write_node)
    graph.set_entry_point("route")
    graph.add_conditional_edges(
        "route",
        pick_next,
        {
            "confirm": "confirm",
            "rag": "rag",
            "mcp_read": "mcp_read",
            "mcp_write": "mcp_write",
        },
    )
    graph.add_edge("confirm", END)
    graph.add_edge("rag", END)
    graph.add_edge("mcp_read", END)
    graph.add_edge("mcp_write", END)
    return graph.compile()