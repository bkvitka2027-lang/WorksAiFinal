import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))

from openai import OpenAI
from schema import AssistantResponse, InvalidModelOutput, validate
from llm import (
    MODEL,
    SYSTEM_INSTRUCTION,
    TEMPERATURE,
    estimate_tokens,
    fit_budget,
    load_rules,
)

client = OpenAI(
    api_key=os.getenv("LLM_API_KEY"),
    base_url=os.getenv("LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/"),
)

FUZZY_INSTRUCTION = "Ти — помічник служби підтримки. Дай коротку відповідь клієнту."

SINGLE_REQUESTS = [
    {"id": "r1", "text": "Скільки йде доставка?"},
    {"id": "r2", "text": "Чи можна повернути товар через 30 днів?"},
    {"id": "r3", "text": "Чи можу я заплатити криптовалютою?"},
    {"id": "r4", "text": "Хочу повернути"},
    {"id": "r5", "text": "Який номер моєї посилки?"},
    {"id": "r6", "text": "Скільки коштує доставка у Львів?"},
]

DIALOGS = [
    {
        "id": "d1",
        "turns": [
            "Добрий день, я хочу повернути товар.",
            "Замовлення № 10458, модель навушників.",
            "Він мені не підійшов за розміром.",
            "Як швидко повернуть кошти?",
        ],
    },
    {
        "id": "d2",
        "turns": [
            "Вітаю! Замовлення A-7723.",
            "Коли приїде доставка?",
            "А якщо я хочу змінити адресу?",
            "Це можливо зробити зараз?",
        ],
    },
]


def _chat(messages):
    start = time.time()
    resp = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        temperature=TEMPERATURE,
    )
    elapsed = time.time() - start
    return resp.choices[0].message.content or "", {
        "prompt_tokens": resp.usage.prompt_tokens,
        "completion_tokens": resp.usage.completion_tokens,
        "total_tokens": resp.usage.total_tokens,
    }, elapsed


def run_fuzzy(text: str):
    messages = [
        {"role": "system", "content": FUZZY_INSTRUCTION},
        {"role": "user", "content": text},
    ]
    raw, usage, elapsed = _chat(messages)
    return raw, usage, elapsed, None


def run_structured(text: str, history=None):
    messages = [{"role": "system", "content": SYSTEM_INSTRUCTION}]
    for m in history or []:
        messages.append(m)
    messages.append({"role": "user", "content": text})
    raw, usage, elapsed = _chat(messages)
    return raw, usage, elapsed, None


def run_context_eng(text: str, history=None):
    rules = load_rules()
    kept, _ = fit_budget(history or [], text, SYSTEM_INSTRUCTION, rules)
    messages = [
        {"role": "system", "content": SYSTEM_INSTRUCTION},
        {"role": "system", "content": f"ПРАВИЛА МАГАЗИНУ:\n{rules}"},
    ]
    messages.extend(kept)
    messages.append({"role": "user", "content": text})
    raw, usage, elapsed = _chat(messages)
    parsed = None
    try:
        parsed = validate(raw)
    except InvalidModelOutput:
        pass
    return raw, usage, elapsed, parsed


CONFIGS = {
    "fuzzy": run_fuzzy,
    "structured": run_structured,
    "context_eng": run_context_eng,
}


def classify(raw: str, parsed, text: str):
    errors = []
    if parsed is None:
        errors.append("syntax")
        return errors
    if parsed.order_number and parsed.order_number not in text and "10458" not in text:
        errors.append("semantic:order_number")
    if parsed.based_on_rules and not parsed.answer_text.strip():
        errors.append("semantic:empty_answer")
    if parsed.needs_clarification and parsed.escalate_to_operator:
        errors.append("behavioral:both_flags")
    return errors


def main():
    results = []
    for cfg_name, fn in CONFIGS.items():
        for req in SINGLE_REQUESTS:
            raw, usage, elapsed, parsed = fn(req["text"])
            results.append({
                "config": cfg_name,
                "case": req["id"],
                "kind": "single",
                "valid_schema": parsed is not None,
                "errors": classify(raw, parsed, req["text"]),
                "tokens": usage,
                "elapsed": round(elapsed, 2),
                "raw": raw[:500],
            })
        for dlg in DIALOGS:
            history = []
            for i, turn in enumerate(dlg["turns"]):
                raw, usage, elapsed, parsed = fn(turn, history)
                results.append({
                    "config": cfg_name,
                    "case": f"{dlg['id']}:turn{i+1}",
                    "kind": "dialog",
                    "valid_schema": parsed is not None,
                    "errors": classify(raw, parsed, turn),
                    "tokens": usage,
                    "elapsed": round(elapsed, 2),
                    "raw": raw[:500],
                })
                if parsed:
                    history.append({"role": "user", "content": turn})
                    history.append({"role": "assistant", "content": parsed.answer_text})

    out = ROOT / "compare" / "results.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    summary = {}
    for r in results:
        c = r["config"]
        s = summary.setdefault(c, {"total": 0, "valid": 0, "errors": 0, "tokens": 0})
        s["total"] += 1
        s["valid"] += int(r["valid_schema"])
        s["errors"] += len(r["errors"])
        s["tokens"] += r["tokens"]["total_tokens"]

    lines = ["# Порівняння конфігурацій (ПР4)", ""]
    lines.append("| Конфігурація | Всього | Валідних за схемою | Помилок | Токенів |")
    lines.append("|---|---|---|---|---|")
    for c, s in summary.items():
        lines.append(f"| {c} | {s['total']} | {s['valid']} | {s['errors']} | {s['tokens']} |")
    lines.append("")
    lines.append("## Класифікація помилок")
    lines.append("- **syntax** — відповідь не є валідним JSON за схемою.")
    lines.append("- **semantic:order_number** — модель вказала номер, якого клієнт не називав.")
    lines.append("- **behavioral:both_flags** — одночасно needs_clarification і escalate_to_operator.")
    lines.append("")
    lines.append("Деталі — у `compare/results.json`.")

    (ROOT / "compare" / "findings.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()