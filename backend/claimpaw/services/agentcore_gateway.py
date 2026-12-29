"""Optional AgentCore Gateway adapter. Disabled unless explicitly enabled."""

from __future__ import annotations

import os


class GatewayDisabledError(RuntimeError):
    """Raised when a paid AgentCore Gateway call is requested without opt-in."""


def gateway_enabled() -> bool:
    return os.getenv("CLAIMPAW_ENABLE_AGENTCORE_GATEWAY", "").lower() in {"1", "true", "yes"}


def gateway_mcp_url() -> str:
    if not gateway_enabled():
        raise GatewayDisabledError(
            "AgentCore Gateway is disabled. Set CLAIMPAW_ENABLE_AGENTCORE_GATEWAY=true "
            "only after a gateway has been approved and created."
        )
    url = os.getenv("CLAIMPAW_GATEWAY_URL", "").strip()
    if not url:
        raise GatewayDisabledError("CLAIMPAW_GATEWAY_URL is required for Gateway MCP access.")
    return url


def describe_gateway_integration() -> dict:
    """Return the planned Gateway mapping. This does not create AWS resources."""
    return {
        "control_plane_client": "bedrock-agentcore-control",
        "create_target_api": "create_gateway_target",
        "mcp_role": (
            "AgentCore Gateway presents as one MCP server and can register a remote "
            "MCP server target after the local ClaimPaw MCP server is reachable."
        ),
        "inbound_auth": ["OAuth JWT", "IAM SigV4"],
        "local_mcp_command": "python -m claimpaw mcp-server",
        "enabled": gateway_enabled(),
        "gateway_url_configured": bool(os.getenv("CLAIMPAW_GATEWAY_URL")),
    }
