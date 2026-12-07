"""Prompts: reusable, parameterized templates a *user* picks (e.g. a slash-menu).

The server fills in the arguments and returns ready-to-send messages. Tool vs
resource vs prompt in one line: tools are chosen by the model, resources are read
by the client, prompts are chosen by the user.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


@dataclass
class Prompt:
    name: str
    description: str
    arguments: list[str]
    render: Callable[[dict], dict]


def _user_message(text: str) -> dict:
    return {"messages": [{"role": "user", "content": {"type": "text", "text": text}}]}


def triage_ticket() -> Prompt:
    def render(args: dict) -> dict:
        ticket = str(args.get("ticket", ""))
        return _user_message(
            "Triage the following support ticket. Give a category and a priority, "
            "then suggest the next action.\n\n" + ticket
        )

    return Prompt(
        name="triage_ticket",
        description="Ask the model to triage a support ticket.",
        arguments=["ticket"],
        render=render,
    )


def summarize_documents() -> Prompt:
    def render(args: dict) -> dict:
        topic = str(args.get("topic", ""))
        return _user_message(
            f'Search the knowledge base for "{topic}", then write a short summary '
            "of what the documents say."
        )

    return Prompt(
        name="summarize_documents",
        description="Summarize a set of documents by topic.",
        arguments=["topic"],
        render=render,
    )
