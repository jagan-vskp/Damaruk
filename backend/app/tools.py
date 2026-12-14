import asyncio
import ipaddress
import socket
from urllib.parse import urljoin, urlsplit

import httpx

from .config import Settings


class ToolError(RuntimeError):
    pass


def _is_public_address(address: str) -> bool:
    return ipaddress.ip_address(address).is_global


async def assert_public_host(hostname: str) -> None:
    try:
        records = await asyncio.get_running_loop().getaddrinfo(hostname, None)
    except socket.gaierror as exc:
        raise ToolError(f"Could not resolve host: {hostname}") from exc
    if not records:
        raise ToolError(f"Could not resolve host: {hostname}")
    addresses = {record[4][0] for record in records}
    if any(not _is_public_address(address) for address in addresses):
        raise ToolError("Web access to private or reserved network addresses is blocked")


class WebFetchTool:
    definition = {
        "name": "web.fetch",
        "description": "Fetch text from a public HTTP(S) URL.",
        "permission": "network",
        "input_schema": {
            "type": "object",
            "properties": {"url": {"type": "string", "format": "uri"}},
            "required": ["url"],
            "additionalProperties": False,
        },
    }

    def __init__(self, settings: Settings) -> None:
        self.timeout = settings.web_request_timeout_seconds
        self.max_bytes = settings.web_max_response_bytes

    async def run(self, arguments: dict) -> dict:
        url = arguments.get("url")
        if not isinstance(url, str):
            raise ToolError("url is required")
        parsed = urlsplit(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ToolError("url must be an absolute HTTP(S) URL")
        for _ in range(4):
            await assert_public_host(parsed.hostname)
            async with httpx.AsyncClient(
                timeout=self.timeout, follow_redirects=False
            ) as client:
                async with client.stream(
                    "GET", url, headers={"User-Agent": "Damaruk/0.1"}
                ) as response:
                    if 300 <= response.status_code < 400 and response.headers.get(
                        "location"
                    ):
                        url = urljoin(url, response.headers["location"])
                        parsed = urlsplit(url)
                        continue
                    response.raise_for_status()
                    content_type = response.headers.get("content-type", "")
                    if not content_type.startswith(
                        ("text/", "application/json", "application/xml")
                    ):
                        raise ToolError("Only text, JSON, and XML responses are allowed")
                    content = bytearray()
                    async for chunk in response.aiter_bytes():
                        if len(content) + len(chunk) > self.max_bytes:
                            raise ToolError("Response exceeds the configured size limit")
                        content.extend(chunk)
                    return {
                        "url": str(response.url),
                        "status": response.status_code,
                        "content_type": content_type,
                        "text": content.decode("utf-8", errors="replace"),
                    }
        raise ToolError("Too many redirects")
