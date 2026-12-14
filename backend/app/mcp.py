import json
import uuid
from typing import Any
from urllib.parse import urlsplit

import httpx

from .config import Settings


class MCPError(RuntimeError):
    pass


class MCPGateway:
    def __init__(self, settings: Settings) -> None:
        try:
            raw_servers = json.loads(settings.mcp_servers_json or "{}")
        except json.JSONDecodeError as exc:
            raise MCPError("MCP_SERVERS_JSON must contain valid JSON") from exc
        if not isinstance(raw_servers, dict):
            raise MCPError("MCP_SERVERS_JSON must be an object")
        self.servers: dict[str, dict[str, Any]] = raw_servers
        self.timeout = settings.web_request_timeout_seconds

    async def list_tools(self) -> list[dict]:
        tools: list[dict] = []
        for server_name, server in self.servers.items():
            result = await self._rpc(server_name, server, "tools/list", {})
            for tool in result.get("tools", []):
                tools.append(
                    {
                        "name": f"mcp:{server_name}:{tool['name']}",
                        "description": tool.get("description", ""),
                        "permission": "read-only",
                        "input_schema": tool.get("inputSchema", {"type": "object"}),
                    }
                )
        return tools

    async def call(self, qualified_name: str, arguments: dict) -> dict:
        parts = qualified_name.split(":", 2)
        if len(parts) != 3 or parts[0] != "mcp":
            raise MCPError("Invalid MCP tool name")
        _, server_name, tool_name = parts
        server = self.servers.get(server_name)
        if server is None:
            raise MCPError(f"Unknown MCP server: {server_name}")
        result = await self._rpc(
            server_name,
            server,
            "tools/call",
            {"name": tool_name, "arguments": arguments},
        )
        return result

    async def _rpc(
        self, server_name: str, server: dict[str, Any], method: str, params: dict
    ) -> dict:
        url = server.get("url")
        if not isinstance(url, str) or not url.startswith(("https://", "http://")):
            raise MCPError(f"MCP server '{server_name}' must define an HTTP(S) url")
        headers = dict(server.get("headers", {}))
        headers.setdefault("Content-Type", "application/json")
        if server.get("auth") == "gcp-id-token":
            parsed_url = urlsplit(url)
            audience = server.get("audience") or (
                f"{parsed_url.scheme}://{parsed_url.netloc}"
            )
            headers["Authorization"] = f"Bearer {await self._gcp_identity_token(audience)}"
        payload = {
            "jsonrpc": "2.0",
            "id": str(uuid.uuid4()),
            "method": method,
            "params": params,
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=False) as client:
                response = await client.post(url, json=payload, headers=headers)
                response.raise_for_status()
                body = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise MCPError(f"MCP server '{server_name}' request failed: {exc}") from exc
        if "error" in body:
            raise MCPError(f"MCP server '{server_name}' error: {body['error']}")
        result = body.get("result")
        if not isinstance(result, dict):
            raise MCPError(f"MCP server '{server_name}' returned an invalid result")
        return result

    async def _gcp_identity_token(self, audience: str) -> str:
        metadata_url = (
            "http://metadata.google.internal/computeMetadata/v1/"
            "instance/service-accounts/default/identity"
        )
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                response = await client.get(
                    metadata_url,
                    params={"audience": audience},
                    headers={"Metadata-Flavor": "Google"},
                )
                response.raise_for_status()
                token = response.text.strip()
        except httpx.HTTPError as exc:
            raise MCPError("Could not obtain Google Cloud identity token") from exc
        if not token:
            raise MCPError("Google Cloud identity token was empty")
        return token
