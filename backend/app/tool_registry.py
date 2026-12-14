import asyncio
from collections.abc import Mapping
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import SchemaError, ValidationError

from .config import Settings
from .mcp import MCPError, MCPGateway
from .tools import ToolError, WebFetchTool


class ToolRegistry:
    def __init__(
        self,
        settings: Settings,
        web_tool: WebFetchTool,
        mcp_gateway: MCPGateway,
    ) -> None:
        self.web_tool = web_tool
        self.mcp_gateway = mcp_gateway
        self.call_timeout = settings.tool_call_timeout_seconds

    async def list_definitions(self) -> list[dict[str, Any]]:
        definitions = [self.web_tool.definition]
        definitions.extend(await self.mcp_gateway.list_tools())
        return definitions

    async def validate_call(self, name: str, arguments: Mapping[str, Any]) -> None:
        definition = await self._find_definition(name)
        schema = definition.get("input_schema")
        if not isinstance(schema, dict):
            raise ToolError(f"Tool '{name}' has an invalid input schema")
        try:
            Draft202012Validator.check_schema(schema)
            Draft202012Validator(schema, format_checker=FormatChecker()).validate(
                dict(arguments)
            )
        except SchemaError as exc:
            raise ToolError(f"Tool '{name}' published an invalid input schema") from exc
        except ValidationError as exc:
            path = ".".join(str(item) for item in exc.absolute_path)
            location = f" at '{path}'" if path else ""
            raise ToolError(f"Invalid arguments for tool '{name}'{location}: {exc.message}") from exc

    async def execute(self, name: str, arguments: Mapping[str, Any]) -> dict:
        await self.validate_call(name, arguments)
        call = self._invoke(name, dict(arguments))
        try:
            return await asyncio.wait_for(call, timeout=self.call_timeout)
        except TimeoutError as exc:
            raise ToolError(
                f"Tool '{name}' exceeded the {self.call_timeout:g}-second limit"
            ) from exc

    async def _find_definition(self, name: str) -> dict[str, Any]:
        if name == self.web_tool.definition["name"]:
            return self.web_tool.definition
        if name.startswith("mcp:"):
            definitions = await self.mcp_gateway.list_tools()
            for definition in definitions:
                if definition.get("name") == name:
                    return definition
            raise ToolError(f"Unknown tool: {name}")
        raise ToolError(f"Unknown tool: {name}")

    async def _invoke(self, name: str, arguments: dict) -> dict:
        if name == self.web_tool.definition["name"]:
            return await self.web_tool.run(arguments)
        if name.startswith("mcp:"):
            return await self.mcp_gateway.call(name, arguments)
        raise ToolError(f"Unknown tool: {name}")
