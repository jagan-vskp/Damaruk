from contextlib import asynccontextmanager
import logging

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload

from .agent import AgentOrchestrator, AgentPlan
from .config import get_settings
from .database import get_db, init_database
from .mcp import MCPError, MCPGateway
from .models import AuditEvent, Conversation, Message
from .schemas import (
    ChatRequest,
    ChatResponse,
    ConversationCreate,
    ConversationDetail,
    ConversationRead,
    ToolDefinition,
    ToolInvokeRequest,
)
from .tools import ToolError, WebFetchTool
from .tool_registry import ToolRegistry

settings = get_settings()
agent = AgentOrchestrator(settings)
web_tool = WebFetchTool(settings)
mcp_gateway = MCPGateway(settings)
tool_registry = ToolRegistry(settings, web_tool, mcp_gateway)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_database()
    yield


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.ui_origin, "null"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


def conversation_or_404(db: Session, conversation_id: str) -> Conversation:
    conversation = db.get(Conversation, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conversation


def add_message(
    db: Session, conversation: Conversation, role: str, content: str, metadata: dict
) -> Message:
    message = Message(
        conversation=conversation,
        role=role,
        content=content,
        metadata_json=metadata,
    )
    db.add(message)
    db.flush()
    return message


@app.get("/health")
def health(db: Session = Depends(get_db)) -> dict:
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok", "version": "0.1.0"}


@app.get("/api/v1/conversations", response_model=list[ConversationRead])
def list_conversations(db: Session = Depends(get_db)):
    return (
        db.query(Conversation)
        .order_by(Conversation.updated_at.desc())
        .limit(100)
        .all()
    )


@app.post("/api/v1/conversations", response_model=ConversationRead, status_code=201)
def create_conversation(
    payload: ConversationCreate, db: Session = Depends(get_db)
):
    conversation = Conversation(title=payload.title)
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation


@app.get(
    "/api/v1/conversations/{conversation_id}", response_model=ConversationDetail
)
def get_conversation(conversation_id: str, db: Session = Depends(get_db)):
    result = db.execute(
        select(Conversation)
        .where(Conversation.id == conversation_id)
        .options(selectinload(Conversation.messages))
    ).scalar_one_or_none()
    if result is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    result.messages.sort(key=lambda item: item.created_at)
    return result


@app.get("/api/v1/tools", response_model=list[ToolDefinition])
async def list_tools():
    try:
        definitions = await tool_registry.list_definitions()
        return [ToolDefinition(**item) for item in definitions]
    except MCPError as exc:
        logger.warning("MCP tool discovery failed: %s", exc)
        return [ToolDefinition(**web_tool.definition)]


async def execute_tool(name: str, arguments: dict) -> dict:
    return await tool_registry.execute(name, arguments)


async def execute_plan(plan: AgentPlan) -> list[dict]:
    if len(plan.tool_calls) > settings.max_tool_calls_per_request:
        raise ToolError(
            "Tool plan exceeds the maximum of "
            f"{settings.max_tool_calls_per_request} calls per request"
        )
    results = []
    for tool_call in plan.tool_calls:
        results.append(
            await tool_registry.execute(tool_call.name, tool_call.arguments)
        )
    return results


@app.post("/api/v1/tools/{name:path}")
async def invoke_tool(
    name: str,
    payload: ToolInvokeRequest,
    db: Session = Depends(get_db),
):
    if name.startswith("mcp:") and not payload.approval:
        raise HTTPException(status_code=403, detail="MCP invocation requires approval")
    try:
        result = await execute_tool(name, payload.arguments)
    except (MCPError, ToolError, ValueError) as exc:
        audit = AuditEvent(
            conversation_id=payload.conversation_id,
            tool_name=name,
            status="failed",
            details={"error": str(exc)},
        )
        db.add(audit)
        db.commit()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.add(
        AuditEvent(
            conversation_id=payload.conversation_id,
            tool_name=name,
            status="succeeded",
            details={"arguments": payload.arguments},
        )
    )
    db.commit()
    return result


@app.post("/api/v1/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest, db: Session = Depends(get_db)):
    conversation = (
        conversation_or_404(db, payload.conversation_id)
        if payload.conversation_id
        else Conversation(title=payload.message[:80])
    )
    db.add(conversation)
    db.flush()
    add_message(db, conversation, "user", payload.message, {})

    plan = agent.plan(payload.message)
    tool_name = plan.tool_calls[-1].name if plan.tool_calls else None
    try:
        if plan.tool_calls:
            tool_results = await execute_plan(plan)
            tool_result = tool_results[-1]
            answer = agent.summarize_tool_result(tool_name, tool_result)
            metadata = {
                "mode": "tool",
                "intent": plan.intent,
                "route": plan.route,
                "plan_reason": plan.reason,
                "tool_results": tool_results,
                "tool_result": tool_result,
            }
        else:
            answer, metadata = await agent.answer_without_tool(
                payload.message, db, conversation
            )
            metadata.update(
                {
                    "intent": plan.intent,
                    "route": plan.route,
                    "plan_reason": plan.reason,
                }
            )
        db.add(
            AuditEvent(
                conversation_id=conversation.id,
                tool_name=tool_name or "agent.respond",
                status="succeeded",
                details={
                    "intent": plan.intent,
                    "tool_calls": [
                        {"name": call.name, "arguments": call.arguments}
                        for call in plan.tool_calls
                    ],
                },
            )
        )
    except (MCPError, ToolError, RuntimeError) as exc:
        answer = f"The request could not be completed: {exc}"
        metadata = {"mode": "error", "error": str(exc)}
        add_message(db, conversation, "assistant", answer, metadata)
        db.add(
            AuditEvent(
                conversation_id=conversation.id,
                tool_name=tool_name or "agent.respond",
                status="failed",
                details={
                    "error": str(exc),
                    "intent": plan.intent,
                    "tool_calls": [
                        {"name": call.name, "arguments": call.arguments}
                        for call in plan.tool_calls
                    ],
                },
            )
        )
        db.commit()
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    message = add_message(db, conversation, "assistant", answer, metadata)
    db.commit()
    db.refresh(message)
    return ChatResponse(
        conversation_id=conversation.id, message=message, tool=tool_name
    )
