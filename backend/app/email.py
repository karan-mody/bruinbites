"""Sending verification emails.

Local development prints the code to the server log, so nothing needs to be configured.
Production sends a real email through Resend's HTTP API.
"""

from __future__ import annotations

import logging
from typing import Protocol

import requests

from app import config

log = logging.getLogger("bruinbites.email")


class EmailSender(Protocol):
    def send_code(self, to: str, code: str, school_name: str) -> None: ...


def _body(code: str, school_name: str) -> str:
    return (
        f"Your BruinBites code is {code}.\n\n"
        f"Enter it on the site to confirm you're a {school_name} student. "
        "It expires in 10 minutes. If you didn't ask for it, you can ignore this email."
    )


class ConsoleSender:
    """Prints the email instead of sending it (local development and tests)."""

    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    def send_code(self, to: str, code: str, school_name: str) -> None:
        self.sent.append((to, code))
        log.warning("Verification code for %s: %s", to, code)
        print(f"[email] to={to} code={code}", flush=True)


class ResendSender:
    def __init__(self, api_key: str, sender: str) -> None:
        if not api_key:
            raise ValueError("RESEND_API_KEY is required when EMAIL_BACKEND=resend")
        self.api_key = api_key
        self.sender = sender

    def send_code(self, to: str, code: str, school_name: str) -> None:
        response = requests.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "from": self.sender,
                "to": [to],
                "subject": f"Your BruinBites code: {code}",
                "text": _body(code, school_name),
            },
            timeout=10,
        )
        response.raise_for_status()


def make_sender() -> EmailSender:
    if config.EMAIL_BACKEND == "resend":
        return ResendSender(config.RESEND_API_KEY, config.EMAIL_FROM)
    if config.EMAIL_BACKEND == "console":
        return ConsoleSender()
    raise ValueError(f"Unknown EMAIL_BACKEND {config.EMAIL_BACKEND!r}")
