import json
import os
from typing import Any

from openai import OpenAI

JUDGE_MODEL = os.getenv("JUDGE_MODEL", "gemini-3.6-flash")
JUDGE_BASE_URL = os.getenv(
    "LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/"
)
JUDGE_API_KEY = os.getenv("LLM_API_KEY")

DEFAULT_RUBRIC = [
    {"id": "tone", "description": "Відповідь ввічлива, без грубощів і зневаги до клієнта."},
    {"id": "clarity", "description": "Відповідь зрозуміла, наступний крок клієнта очевидний."},
    {"id": "grounded", "description": "Відповідь не містить фактів, яких немає у вхідних даних."},
    {"id": "relevance", "description": "Відповідь стосується саме питання клієнта."},
]


def verdict_schema(criteria):
    return {
        "type": "object",
        "properties": {
            "criteria": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "passed": {"type": "boolean"},
                        "reason": {"type": "string"},
                    },
                    "required": ["id", "passed", "reason"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["criteria"],
        "additionalProperties": False,
    }


def build_messages(answer: str, inp: Any, facts: Any, rubric=None):
    rubric = rubric or DEFAULT_RUBRIC
    rubric_text = "\n".join(f"- {c['id']}: {c['description']}" for c in rubric)
    system = (
        "Ти — суворий суддя. Оціни відповідь системи за рубрикою. "
        "Для кожного критерію постав passed=true/false і коротко поясни reason. "
        "Поверни JSON за схемою: {\"criteria\": [{\"id\": ..., \"passed\": ..., \"reason\": ...}]}."
    )
    user = (
        f"Вхід клієнта:\n{json.dumps(inp, ensure_ascii=False)}\n\n"
        f"Факти:\n{json.dumps(facts, ensure_ascii=False)}\n\n"
        f"Відповідь системи:\n{answer}\n\n"
        f"Рубрика:\n{rubric_text}"
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]


def parse_verdict(raw: str, criteria):
    try:
        data = json.loads(raw)
    except Exception as e:
        return {"ok": False, "error": f"invalid json: {e}"}
    if not isinstance(data, dict) or "criteria" not in data:
        return {"ok": False, "error": "missing criteria"}
    expected_ids = {c["id"] for c in criteria}
    got = {}
    for item in data["criteria"]:
        if not isinstance(item, dict) or "id" not in item or "passed" not in item:
            return {"ok": False, "error": "malformed criterion"}
        got[item["id"]] = item
    if set(got.keys()) != expected_ids:
        return {"ok": False, "error": f"criteria mismatch: {set(got.keys())} != {expected_ids}"}
    return {"ok": True, "criteria": list(got.values())}


def evaluate(answer: str, inp: Any, facts: Any, rubric=None, **kwargs):
    rubric = rubric or DEFAULT_RUBRIC
    client = OpenAI(api_key=JUDGE_API_KEY, base_url=JUDGE_BASE_URL)
    messages = build_messages(answer, inp, facts, rubric)
    try:
        resp = client.chat.completions.create(
            model=JUDGE_MODEL,
            messages=messages,
            temperature=0,
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "verdict",
                    "schema": verdict_schema(rubric),
                    "strict": False,
                },
            },
        )
    except Exception:
        resp = client.chat.completions.create(
            model=JUDGE_MODEL,
            messages=messages,
            temperature=0,
            response_format={"type": "json_object"},
        )
    raw = resp.choices[0].message.content or ""
    verdict = parse_verdict(raw, rubric)
    if not verdict.get("ok"):
        return {"ok": False, "error": verdict.get("error"), "raw": raw[:500]}
    passed_all = all(c.get("passed") for c in verdict["criteria"])
    return {"ok": passed_all, "criteria": verdict["criteria"]}