import os
import sys
import logging
from pathlib import Path
from typing import Dict, List
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from llm import ask, LLMError, MODEL
from schema import AssistantResponse

logger = logging.getLogger("pr4.main")

app = FastAPI()
templates = Jinja2Templates(directory=str(APP_DIR / "templates"))

sessions: Dict[str, List[Dict[str, str]]] = {}


class ChatRequest(BaseModel):
    session_id: str
    message: str


class ChatResponse(BaseModel):
    answer_text: str
    topic: str
    based_on_rules: bool
    needs_clarification: bool
    escalate_to_operator: bool
    order_number: str | None
    model: str
    elapsed_seconds: float
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


def _safe_fallback() -> AssistantResponse:
    return AssistantResponse(
        answer_text="Вибачте, не вдалося отримати коректну відповідь. Передам звернення оператору.",
        topic="unknown",
        based_on_rules=False,
        needs_clarification=False,
        escalate_to_operator=True,
        order_number=None,
    )


@app.exception_handler(LLMError)
async def llm_error_handler(request: Request, exc: LLMError):
    logger.error("LLM error: %s (status %s)", exc, exc.status_code)
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": str(exc), "error_type": type(exc).__name__},
    )


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")


@app.post("/api/chat", response_model=ChatResponse)
async def api_chat(req: ChatRequest):
    history = sessions.setdefault(req.session_id, [])

    try:
        parsed, usage, elapsed, truncated = ask(history, req.message)
    except LLMError:
        raise

    if truncated:
        logger.info("session %s: history truncated to fit budget", req.session_id)

    history.append({"role": "user", "content": req.message})
    history.append({"role": "assistant", "content": parsed.answer_text})

    return ChatResponse(
        answer_text=parsed.answer_text,
        topic=parsed.topic,
        based_on_rules=parsed.based_on_rules,
        needs_clarification=parsed.needs_clarification,
        escalate_to_operator=parsed.escalate_to_operator,
        order_number=parsed.order_number,
        model=MODEL,
        elapsed_seconds=round(elapsed, 2),
        prompt_tokens=usage["prompt_tokens"],
        completion_tokens=usage["completion_tokens"],
        total_tokens=usage["total_tokens"],
    )


@app.post("/chat", response_model=ChatResponse)
async def chat_legacy(req: ChatRequest):
    return await api_chat(req)