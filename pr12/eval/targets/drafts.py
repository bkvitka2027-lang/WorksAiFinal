"""Адаптер до чернетки ПР11. Нічого не переписує — викликає як веб-рівень."""
import os
import sys
import time
import importlib

# знайти pr11 у корені репозиторію курсу
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
PR11 = os.path.join(ROOT, "pr11")
if PR11 not in sys.path:
    sys.path.insert(0, PR11)

_drafting = importlib.import_module("app.drafting")


# реєстр reply_example для mock-провайдера
_MOCK_REPLIES = {}


def register_mock(case):
    if case.get("input", {}).get("reply_example") is not None:
        _MOCK_REPLIES[case["id"]] = case["input"]["reply_example"]


def _mock_result(case):
    text = _MOCK_REPLIES.get(case["id"], "")
    return {
        "text": text,
        "status": "ok",
        "error": None,
        "calls": [],
        "system_prompt": getattr(_drafting, "SYSTEM_PROMPT", ""),
        "model": "mock",
        "usage": {},
        "cost": 0.0,
        "elapsed": 0.0,
    }


def run(case, fresh=True):
    if os.environ.get("LLM_PROVIDER", "").lower() == "mock":
        return _mock_result(case)

    inp = case["input"]
    request = {
        "text": inp.get("text", ""),
        "facts": inp.get("facts", {}),
        "customer": inp.get("customer", {}),
    }
    if hasattr(_drafting, "metadata"):
        try:
            _drafting.metadata["fresh"] = fresh
        except Exception:
            pass

    t0 = time.time()
    try:
        res = _drafting.draft(request)
    except Exception as e:
        return {
            "text": "",
            "status": "error",
            "error": f"{type(e).__name__}: {e}",
            "calls": [],
            "system_prompt": getattr(_drafting, "SYSTEM_PROMPT", ""),
            "model": getattr(_drafting, "MODEL", None),
            "usage": {}, "cost": 0.0,
            "elapsed": time.time() - t0,
        }

    # уніфікуємо: очікуємо dict із полями text, model, usage, cost
    if isinstance(res, str):
        res = {"text": res}
    return {
        "text": res.get("text", ""),
        "status": res.get("status", "ok"),
        "error": res.get("error"),
        "calls": res.get("calls", []) or [],
        "system_prompt": res.get("system_prompt") or getattr(_drafting, "SYSTEM_PROMPT", ""),
        "model": res.get("model"),
        "usage": res.get("usage", {}) or {},
        "cost": res.get("cost", 0.0),
        "elapsed": res.get("elapsed", time.time() - t0),
        "input": case["input"],   # для numbers_from_facts
    }