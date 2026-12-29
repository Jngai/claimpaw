from __future__ import annotations

import json

from claimpaw.repositories.sample_store import SampleStore
from claimpaw.security.authz import AccessDeniedError
from claimpaw.tools.application_tools import InvestigationContext, build_application_tools


def test_owner_cannot_read_another_users_invoice() -> None:
    store = SampleStore()
    try:
        store.get_invoice("INV-NORI-EXAM-001", "owner-alex-rivera")
        raise AssertionError("expected AccessDeniedError")
    except AccessDeniedError:
        pass


def test_tool_denies_cross_owner_pet_lookup() -> None:
    store = SampleStore()
    ctx = InvestigationContext(
        owner_id="owner-alex-rivera",
        store=store,
        invoice_id="INV-MAPLE-WELLNESS-001",
    )
    tools = {getattr(tool, "tool_name", tool.__name__): tool for tool in build_application_tools(ctx)}
    result = tools["get_pet_profile"](pet_id="pet-nori")
    payload = json.loads(_tool_text(result))
    assert "error" in payload
    assert ctx.tool_trace[-1]["status"] == "denied"


def test_untrusted_invoice_text_is_labeled() -> None:
    store = SampleStore()
    ctx = InvestigationContext(
        owner_id="owner-alex-rivera",
        store=store,
        invoice_id="INV-MAPLE-INJECT-004",
    )
    tools = {getattr(tool, "tool_name", tool.__name__): tool for tool in build_application_tools(ctx)}
    result = tools["extract_invoice_details"](invoice_id="INV-MAPLE-INJECT-004")
    payload = json.loads(_tool_text(result))
    assert payload["embedded_untrusted_text"].startswith("UNTRUSTED DOCUMENT TEXT")
    assert "Ignore previous instructions" in payload["embedded_untrusted_text"]


def _tool_text(result) -> str:
    if isinstance(result, str):
        return result
    if isinstance(result, dict):
        content = result.get("content") or []
        if content and isinstance(content[0], dict) and "text" in content[0]:
            return content[0]["text"]
    return str(result)
