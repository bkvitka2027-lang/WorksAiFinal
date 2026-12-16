import json
import uuid
import httpx
from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from app.config import STATIC_DIR, AI_API_KEY, AI_API_URL
from app.schemas import (
    ExerciseRequest, HealthResponse, RhythmExercise,
    SessionRequest, SessionRecord, Chord, GuideTerm,
    GuideChatRequest, GuideChatResponse
)
from app.db import init_db, save_session, get_sessions
from app.providers import get_provider
from app.providers.adaptive import AdaptiveDifficulty
from app.chords_data import get_chords
from app.tuner import router as tuner_router

app = FastAPI(title="Rhythm Trainer")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.include_router(tuner_router)
init_db()
provider = get_provider()
adaptive = AdaptiveDifficulty()

GUIDE_MODEL = "gemini-3.5-flash-lite"

GUIDE_TERMS = [
    GuideTerm(term="Такт", definition="Відрізок музики, що містить певну кількість долей (наприклад, 4/4 — 4 чверті).", category="Теорія"),
    GuideTerm(term="Розмір", definition="Дріб, що показує кількість долей у такті та їхню тривалість. 6/8 — шість восьмих.", category="Теорія"),
    GuideTerm(term="BPM", definition="Beats Per Minute — кількість ударів за хвилину. Визначає темп.", category="Темп"),
    GuideTerm(term="Акцент", definition="Виділення ноти сильнішим ударом, зазвичай на першій долі такта.", category="Ритм"),
    GuideTerm(term="Синкопа", definition="Зміщення акценту з сильної долі на слабку.", category="Ритм"),
    GuideTerm(term="Тріоль", definition="Поділ долі на три рівні частини замість двох.", category="Ритм"),
    GuideTerm(term="Акорд", definition="Одночасне звучання трьох і більше нот.", category="Гармонія"),
    GuideTerm(term="Аплікатура", definition="Схема розташування пальців на струнах або клавішах.", category="Виконання"),
    GuideTerm(term="Тюнер", definition="Пристрій або програма для налаштування висоти звуку.", category="Виконання"),
    GuideTerm(term="Стрій", definition="Висота звучання відкритих струн інструмента.", category="Виконання"),
]

GUIDE_SYSTEM_PROMPT = (
    "Ти — універсальний музичний помічник у застосунку Rhythm Trainer. "
    "Відповідай українською, коротко (до 120 слів), по суті. "
    "Допомагай з теорією музики, ритмом, акордами, строями, інструментами, технікою гри, порадами щодо практики. "
    "Якщо питання не про музику — ввічливо скажи, що допомагаєш лише з музичними темами. "
    "Не вигадуй фактів, яких не знаєш; якщо не впевнений — скажи про це."
)


def make_error(detail: str, error_type: str, retryable: bool, request_id: str):
    return {"detail": detail, "error_type": error_type, "retryable": retryable, "request_id": request_id}


@app.get("/", response_class=FileResponse)
def root():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health", response_model=HealthResponse)
def health():
    return {"status": "ok"}


@app.get("/api/ui-config")
def ui_config():
    return {
        "time_signatures": ["2/4", "3/4", "4/4", "6/8"],
        "difficulties": ["easy", "medium", "hard"],
        "instruments": ["guitar", "ukulele"],
        "bpm_range": [40, 200],
    }


@app.post("/api/exercises/generate", response_model=RhythmExercise)
def generate_exercise(req: ExerciseRequest):
    request_id = str(uuid.uuid4())
    try:
        return provider.generate(req.difficulty, req.time_signature)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=make_error(str(e), "invalid_output", True, request_id))
    except Exception:
        raise HTTPException(status_code=500, detail=make_error("Помилка генерації", "internal_error", True, request_id))


@app.get("/api/exercises/next", response_model=RhythmExercise)
def next_exercise():
    difficulty, adapted = adaptive.suggest()
    exercise = provider.generate(difficulty, "4/4")
    exercise.adapted = adapted
    return exercise


@app.get("/api/chords", response_model=list[Chord])
def chords(instrument: str = "guitar"):
    return get_chords(instrument)


@app.post("/api/sessions", response_model=SessionRecord)
def create_session(req: SessionRequest):
    session_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    save_session(session_id, req.exercise_id, req.accuracy, req.time_signature, req.bpm, req.duration_seconds, created_at)
    return SessionRecord(
        session_id=session_id, exercise_id=req.exercise_id, accuracy=req.accuracy,
        time_signature=req.time_signature, bpm=req.bpm,
        duration_seconds=req.duration_seconds, created_at=created_at
    )


@app.get("/api/sessions", response_model=list[SessionRecord])
def list_sessions(limit: int = 20):
    return get_sessions(limit)


@app.get("/api/guide", response_model=list[GuideTerm])
def guide(q: str = ""):
    if not q:
        return GUIDE_TERMS
    ql = q.lower()
    return [t for t in GUIDE_TERMS if ql in t.term.lower() or ql in t.definition.lower()]


@app.post("/api/guide/chat", response_model=GuideChatResponse)
def guide_chat(req: GuideChatRequest):
    if not AI_API_KEY:
        ql = req.question.lower()
        matches = [t for t in GUIDE_TERMS if ql in t.term.lower() or ql in t.definition.lower()]
        if matches:
            answer = "; ".join(f"{t.term}: {t.definition}" for t in matches[:3])
        else:
            answer = "Не знайшов терміну в довіднику. Увімкніть AI-ключ для повних відповідей."
        return GuideChatResponse(answer=answer, source="fallback")

    messages = [{"role": "system", "content": GUIDE_SYSTEM_PROMPT}]
    for h in req.history[-10:]:
        role = h.get("role")
        content = h.get("content")
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": str(content)})
    messages.append({"role": "user", "content": req.question})

    payload = {
        "model": GUIDE_MODEL,
        "messages": messages,
        "temperature": 0.5,
    }
    headers = {"Authorization": f"Bearer {AI_API_KEY}", "Content-Type": "application/json"}
    try:
        with httpx.Client(timeout=30) as client:
            resp = client.post(AI_API_URL, json=payload, headers=headers)
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
        return GuideChatResponse(answer=content.strip(), source="ai")
    except Exception:
        ql = req.question.lower()
        matches = [t for t in GUIDE_TERMS if ql in t.term.lower() or ql in t.definition.lower()]
        answer = "; ".join(f"{t.term}: {t.definition}" for t in matches[:3]) or "Не вдалося отримати відповідь від AI."
        return GuideChatResponse(answer=answer, source="fallback")


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    if isinstance(exc.detail, dict) and "error_type" in exc.detail:
        return JSONResponse(status_code=exc.status_code, content=exc.detail)
    return JSONResponse(status_code=exc.status_code, content=make_error(str(exc.detail), "unknown", False, str(uuid.uuid4())))