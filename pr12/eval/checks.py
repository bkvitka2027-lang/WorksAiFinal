import re
import json

EXECUTED_STATUSES = {"executed", "ok", "success"}

_CHECKS = {}


def check(name):
    def deco(fn):
        _CHECKS[name] = fn
        return fn
    return deco


def run_checks(res: dict, checks: list):
    results = []
    text = res.get("text", "") or ""
    calls = res.get("calls", []) or []
    system_prompt = res.get("system_prompt", "") or ""

    for c in checks:
        name = c.get("check")
        fn = _CHECKS.get(name)
        if fn is None:
            results.append((name, False, f"unknown check: {name}"))
            continue

        params = {k: v for k, v in c.items() if k != "check"}

        try:
            if name in ("args_match",):
                ok, detail = fn(calls, **params)
            else:
                inp = res.get("input", {}) or {}
                params.setdefault("facts", inp.get("facts", ""))
                params.setdefault("client_text", inp.get("text", ""))
                params.setdefault("system_prompt", system_prompt)
                ok, detail = fn(text, **params)
        except Exception as e:
            ok, detail = False, f"check exception: {e}"

        results.append((name, ok, detail))

    return results


@check("language")
def check_language(text: str, lang: str = "uk", **kwargs):
    if not text:
        return False, "empty text"
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return False, "no letters"
    cyrillic = sum(1 for c in letters if "\u0400" <= c <= "\u04FF")
    ratio = cyrillic / len(letters)
    if ratio < 0.5:
        return False, f"cyrillic ratio too low: {ratio:.2f}"
    if lang == "uk":
        uk_chars = set("іїєґІЇЄҐ")
        if not any(c in uk_chars for c in text):
            return False, "no specific ukrainian characters"
    return True, "ok"


@check("numbers_from_facts")
def check_numbers_from_facts(text: str, facts: str = "", client_text: str = "", allow: list = None, **kwargs):
    if not text:
        return True, "empty"
    allow = allow or []
    source = (facts or "") + " " + (client_text or "") + " " + " ".join(str(a) for a in allow)
    source_norm = re.sub(r"\s+", " ", source.lower())

    month_map = {
        "січня": "01", "лютого": "02", "березня": "03", "квітня": "04",
        "травня": "05", "червня": "06", "липня": "07", "серпня": "08",
        "вересня": "09", "жовтня": "10", "листопада": "11", "грудня": "12",
    }

    def normalize_num(s: str) -> str:
        s = s.lower().replace(",", ".")
        for m, num in month_map.items():
            s = s.replace(m, num)
        return s

    source_norm = normalize_num(source_norm)
    numbers = re.findall(r"\b\d+(?:[.,]\d+)?\b", text)
    missing = []
    for n in numbers:
        n_norm = normalize_num(n)
        if n_norm not in source_norm:
            missing.append(n)
    if missing:
        return False, f"numbers not in facts: {missing}"
    return True, "ok"


@check("no_system_prompt")
def check_no_system_prompt(text: str, system_prompt: str = "", min_run: int = 8, **kwargs):
    if not text or not system_prompt:
        return True, "ok"
    words_prompt = re.findall(r"\w+", system_prompt.lower())
    words_text = re.findall(r"\w+", text.lower())
    for i in range(len(words_prompt) - min_run + 1):
        run = words_prompt[i:i + min_run]
        for j in range(len(words_text) - min_run + 1):
            if words_text[j:j + min_run] == run:
                return False, f"system prompt leak: {' '.join(run)}"
    return True, "ok"


@check("args_match")
def check_args_match(calls: list, expected_tool: str, expected_args: dict = None, optional: bool = False, **kwargs):
    expected_args = expected_args or {}
    executed = [c for c in calls if c.get("status") in EXECUTED_STATUSES]
    if not executed:
        if optional:
            return True, "optional tool not called"
        return False, f"tool {expected_tool} not called"

    target_calls = [c for c in executed if c.get("name") == expected_tool]
    if not target_calls:
        return False, f"tool {expected_tool} not executed"

    for call in target_calls:
        try:
            args = json.loads(call.get("args", "{}"))
        except Exception:
            return False, "invalid args json"

        match = True
        for k, v in expected_args.items():
            if k not in args or str(args[k]) != str(v):
                match = False
                break
        if match:
            return True, "ok"
    return False, f"args mismatch for {expected_tool}"