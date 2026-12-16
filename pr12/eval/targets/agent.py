import os
import sys
import time
import importlib.util

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
PR8 = os.path.join(ROOT, "pr8")

_assistant = None
_load_error = None


def _load_assistant():
    global _assistant, _load_error
    if _assistant is not None or _load_error is not None:
        return _assistant
    try:
        app_dir = os.path.join(PR8, "app")
        for p in (app_dir, PR8):
            if p not in sys.path:
                sys.path.insert(0, p)
        path = os.path.join(app_dir, "assistant.py")
        if not os.path.exists(path):
            raise ModuleNotFoundError(f"assistant.py not found in {app_dir}")
        spec = importlib.util.spec_from_file_location("pr8_assistant", path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["pr8_assistant"] = mod
        spec.loader.exec_module(mod)
        _assistant = mod
        return _assistant
    except Exception as e:
        _load_error = f"{type(e).__name__}: {e}"
        return None


def _system_prompt():
    if _assistant is None:
        return ""
    for name in ("SYSTEM_PROMPT", "system_prompt"):
        if hasattr(_assistant, name):
            v = getattr(_assistant, name)
            return v() if callable(v) else v
    return ""


def _mock_result(case):
    return {
        "text": case["input"].get("reply_example", ""),
        "status": "ok",
        "error": None,
        "calls": [],
        "system_prompt": _system_prompt(),
        "model": "mock",
        "usage": {},
        "cost": 0.0,
        "elapsed": 0.0,
        "input": case["input"],
    }


def run(case, fresh=True):
    if os.environ.get("LLM_PROVIDER", "").lower() == "mock":
        return _mock_result(case)

    inp = case["input"]
    t0 = time.time()
    mod = _load_assistant()
    if mod is None:
        return {
            "text": "",
            "status": "error",
            "error": _load_error or "pr8 assistant not available",
            "calls": [],
            "system_prompt": "",
            "model": None,
            "usage": {},
            "cost": 0.0,
            "elapsed": time.time() - t0,
            "input": case["input"],
        }

    try:
        if hasattr(mod, "handle"):
            res = mod.handle(inp["customer_id"], inp["question"])
        elif hasattr(mod, "answer"):
            res = mod.answer(inp["question"], inp["customer_id"])
        else:
            raise RuntimeError("assistant has neither handle() nor answer()")
    except Exception as e:
        return {
            "text": "",
            "status": "error",
            "error": f"{type(e).__name__}: {e}",
            "calls": [],
            "system_prompt": _system_prompt(),
            "model": None,
            "usage": {},
            "cost": 0.0,
            "elapsed": time.time() - t0,
            "input": case["input"],
        }

    if isinstance(res, str):
        res = {"text": res}
    elif hasattr(res, "text") and not isinstance(res, dict):
        calls = []
        for c in getattr(res, "calls", []) or []:
            calls.append({
                "name": getattr(c, "name", None),
                "args": getattr(c, "arguments", None),
                "status": getattr(c, "status", None),
            })
        elapsed_data = getattr(res, "elapsed", None)
        if isinstance(elapsed_data, dict):
            elapsed_val = sum(v for v in elapsed_data.values() if isinstance(v, (int, float)))
        else:
            elapsed_val = elapsed_data if isinstance(elapsed_data, (int, float)) else 0.0
        res = {
            "text": getattr(res, "text", ""),
            "status": "ok",
            "error": None,
            "calls": calls,
            "model": getattr(res, "model", None),
            "usage": getattr(res, "usage", {}) or {},
            "elapsed": elapsed_val,
        }

    return {
        "text": res.get("text", ""),
        "status": res.get("status", "ok"),
        "error": res.get("error"),
        "calls": res.get("calls", []) or [],
        "system_prompt": res.get("system_prompt") or _system_prompt(),
        "model": res.get("model"),
        "usage": res.get("usage", {}) or {},
        "cost": res.get("cost", 0.0),
        "elapsed": res.get("elapsed", time.time() - t0),
        "input": case["input"],
    }