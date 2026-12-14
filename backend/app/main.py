from contextlib import asynccontextmanager
import logging

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload

from .agent import AgentOrchestrator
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

settings = get_settings()
agent = AgentOrchestrator(settings)
web_tool = WebFetchTool(settings)
mcp_gateway = MCPGateway(settings)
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
    tools = [ToolDefinition(**web_tool.definition)]
    try:
        tools.extend(ToolDefinition(**item) for item in await mcp_gateway.list_tools())
    except MCPError as exc:
        logger.warning("MCP tool discovery failed: %s", exc)
    return tools


async def execute_tool(name: str, arguments: dict) -> dict:
    if name == "web.fetch":
        return await web_tool.run(arguments)
    if name.startswith("mcp:"):
        return await mcp_gateway.call(name, arguments)
    raise ToolError(f"Unknown tool: {name}")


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

    tool_name, tool_arguments = agent.plan(payload.message)
    try:
        if tool_name:
            tool_result = await execute_tool(tool_name, tool_arguments)
            answer = agent.summarize_tool_result(tool_name, tool_result)
            metadata = {"mode": "tool", "tool_result": tool_result}
        else:
            answer, metadata = await agent.answer_without_tool(
                payload.message, db, conversation
            )
            tool_result = None
        db.add(
            AuditEvent(
                conversation_id=conversation.id,
                tool_name=tool_name or "agent.respond",
                status="succeeded",
                details={"arguments": tool_arguments},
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
                details={"error": str(exc)},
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
