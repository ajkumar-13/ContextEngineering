"""tool-library: a small MCP server for the assistant of an invented village tool library.

It offers three tools, one resource and one prompt. Members borrow tools against a deposit,
and repay_deposit pays it back. Look for the checks in its body: they run on every call,
whatever the model has read or been told. The policy document states further rules that no
code here checks. They are left out on purpose, and the post discusses them.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, Field, validate_call
from mcp.server import MCPServer

DATA = Path(__file__).parent / "data"
LOANS: list[dict] = json.loads((DATA / "loans.json").read_text(encoding="utf-8"))
REPAY_LIMIT = 100  # dollars; above this, a person has to confirm

mcp = MCPServer("tool-library")


# -- tool 1: search_loans (read) ---------------------------------------------

class SearchLoansResult(BaseModel):
    matches: list[dict]
    count: int


@mcp.tool(
    description=(
        "Search loans by member email or by loan id. "
        "Use this when the user provides either piece of information. "
        "Do NOT use it to pay a deposit back; use `repay_deposit` for that."
    ),
)
@validate_call  # checks the Field constraints on a direct Python call too, not only on tools/call
def search_loans(
    email: Annotated[str | None, Field(description="Member email")] = None,
    loan_id: Annotated[str | None, Field(description="Loan id (e.g. LOAN-1234)")] = None,
) -> SearchLoansResult:
    if not email and not loan_id:
        raise ValueError("Provide email or loan_id (or both).")
    matches = [
        loan for loan in LOANS
        if (not email or loan["email"].lower() == email.lower())
        and (not loan_id or loan["id"] == loan_id)
    ]
    return SearchLoansResult(matches=matches, count=len(matches))


# -- tool 2: repay_deposit (write, with a permission boundary) ---------------

class RepayDepositResult(BaseModel):
    ok: bool
    payment_id: str | None = None
    requires_confirmation: bool = False
    reason: str | None = None


@mcp.tool(
    description=(
        f"Pay back the deposit of a loan. Confirm the amount and loan id with "
        f"the user before calling. Payments over ${REPAY_LIMIT} require "
        f"human confirmation; the tool will return requires_confirmation=true "
        f"and not actually pay."
    ),
)
@validate_call
def repay_deposit(
    loan_id: Annotated[str, Field(description="Loan id")],
    amount: Annotated[float, Field(gt=0, description="Amount in USD")],
    reason: Annotated[str, Field(min_length=4, description="Short reason")],
) -> RepayDepositResult:
    loan = next((entry for entry in LOANS if entry["id"] == loan_id), None)
    if loan is None:
        return RepayDepositResult(ok=False, reason="loan_not_found")
    if amount > loan["deposit"]:  # the deposit comes from the record, never from the model
        return RepayDepositResult(ok=False, reason="amount_exceeds_deposit")
    if amount > REPAY_LIMIT:
        return RepayDepositResult(
            ok=False,
            requires_confirmation=True,
            reason=(
                f"Payment of ${amount:.2f} exceeds the ${REPAY_LIMIT} "
                "limit. Route to the treasurer's queue."
            ),
        )
    payment_id = f"PAY-{loan_id[-4:]}-{int(amount)}"  # a demo: nothing is paid and nothing is recorded
    return RepayDepositResult(ok=True, payment_id=payment_id)


# -- tool 3: escalate_to_human (workflow) ------------------------------------

class EscalateResult(BaseModel):
    ticket_id: str
    queue: str


@mcp.tool(
    description=(
        "Create a human-handoff ticket. Use when the user asks for a human, "
        "when the issue is not about loans or deposits, or when repay_deposit "
        "returns requires_confirmation=true."
    ),
)
@validate_call
def escalate_to_human(
    summary: Annotated[str, Field(min_length=10)],
    queue: Annotated[str, Field(pattern="^(general|treasurer|repairs)$")] = "general",
) -> EscalateResult:
    digest = hashlib.sha256(summary.encode("utf-8")).hexdigest()
    ticket_id = f"TKT-{int(digest, 16) % 10_000:04d}"  # a demo id; a real ticket system assigns its own
    return EscalateResult(ticket_id=ticket_id, queue=queue)


# -- resource: the deposit policy --------------------------------------------

@mcp.resource("file://deposit_policy.md")
def deposit_policy() -> str:
    return (DATA / "deposit_policy.md").read_text(encoding="utf-8")


# -- prompt: triage_intake ---------------------------------------------------

@mcp.prompt("triage_intake")
def triage_intake(member_msg: str) -> str:
    template = (Path(__file__).parent / "prompts" / "triage_intake.md").read_text(encoding="utf-8")
    return template.format(member_msg=member_msg)


if __name__ == "__main__":
    mcp.run()  # stdio, the default transport
