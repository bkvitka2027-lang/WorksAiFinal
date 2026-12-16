from dotenv import load_dotenv
from pathlib import Path

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

import os
import json
import time
import logging
from typing import List, Dict, Tuple, Any
from openai import (
    OpenAI,
    APIError,
    APITimeoutError,
    RateLimitError,
    AuthenticationError,
    BadRequestError,
)

from schema import AssistantResponse, InvalidModelOutput, output_schema, validate

logger = logging.getLogger("pr4.llm")

APP_DIR = Path(__file__).resolve().parent
BASE_DIR = APP_DIR.parent
RULES_PATH = BASE_DIR / "context.md"

client = OpenAI(
    api_key=os.getenv("LLM_API_KEY"),
    base_url=os.getenv("LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/"),
)

MODEL = os.getenv("LLM_MODEL", "gemini-3.5-flash-lite")
TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.2"))
TOKEN_BUDGET = int(os.getenv("LLM_TOKEN_BUDGET", "3000"))
RESPONSE_RESERVE = int(os.getenv("LLM_RESPONSE_RESERVE", "500"))
MAX_ATTEMPTS = int(os.getenv("LLM_MAX_ATTEMPTS", "2"))


class LLMError(Exception):
    status_code = 502


class LLMTimeout(LLMError):
    status_code = 504


class LLMRateLimited(LLMError):
    status_code = 429


class LLMAuthError(LLMError):
    status_code = 502


class LLMUnavailable(LLMError):
    status_code = 503


class LLMInvalidOutput(LLMError):
    status_code = 422


def load_rules() -> str:
    if not RULES_PATH.exists():
        alt = APP_DIR / "context.md"
        if alt.exists():
            return alt.read_text(encoding="utf-8")
        logger.warning("context.md not found at %s", RULES_PATH)
        return ""
    return RULES_PATH.read_text(encoding="utf-8")


def estimate_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, len(text) // 2)


def fit_budget(
    history: List[Dict[str, str]],
    current_message: str,
    instruction: str,
    rules: str,
    budget: int = TOKEN_BUDGET,
    reserve: int = RESPONSE_RESERVE,
) -> Tuple[List[Dict[str, str]], bool]:
    fixed = (
        estimate_tokens(instruction)
        + estimate_tokens(rules)
        + estimate_tokens(current_message)
        + reserve
    )
    available = max(0, budget - fixed)

    kept: List[Dict[str, str]] = []
    used = 0
    truncated = False

    for msg in reversed(history):
        cost = estimate_tokens(msg.get("content", "")) + 4
        if used + cost > available:
            truncated = True
            break
        kept.append(msg)
        used += cost

    kept.reverse()
    return kept, truncated


SYSTEM_INSTRUCTION = """Ти — помічник служби підтримки інтернет-магазину «Сузір'я».
Твоя роль: відповідати клієнту ЛИШЕ на підставі правил, наданих окремим блоком.
Обмеження:
- Не вигадуй правил, строків, сум і номерів, яких немає в правилах або в історії.
- Якщо правила не містять відповіді — постав based_on_rules=false і escalate_to_operator=true.
- Якщо бракує даних (наприклад, номера замовлення) — needs_clarification=true і попроси уточнення.
- Відповідай українською, коротко (до 120 слів), без markdown.
- Повертай СУВОРО один JSON-об'єкт без пояснень довкола.

Поля відповіді:
- answer_text: текст для клієнта;
- topic: один із ["return","delivery","payment","other","unknown"];
- based_on_rules: true/false;
- needs_clarification: true/false;
- escalate_to_operator: true/false;
- order_number: рядок або null.

Приклади межових випадків:
1. Відповідь є в правилах.
   Клієнт: «Скільки йде доставка?»
   {"answer_text":"Стандартна доставка займає 3–5 робочих днів.","topic":"delivery","based_on_rules":true,"needs_clarification":false,"escalate_to_operator":false,"order_number":null}
2. Відповіді немає в правилах.
   Клієнт: «Чи можна оплатити криптовалютою?»
   {"answer_text":"Правила не містять інформації про оплату криптовалютою. Передам звернення оператору.","topic":"payment","based_on_rules":false,"needs_clarification":false,"escalate_to_operator":true,"order_number":null}
3. Звернення неоднозначне.
   Клієнт: «Хочу повернути»
   {"answer_text":"Будь ласка, надайте номер замовлення та причину повернення.","topic":"return","based_on_rules":true,"needs_clarification":true,"escalate_to_operator":false,"order_number":null}
"""


def build_messages(
    history: List[Dict[str, str]],
    user_message: str,
) -> Tuple[List[Dict[str, str]], bool]:
    rules = load_rules()
    kept, truncated = fit_budget(history, user_message, SYSTEM_INSTRUCTION, rules)

    messages: List[Dict[str, str]] = [
        {"role": "system", "content": SYSTEM_INSTRUCTION},
        {"role": "system", "content": f"ПРАВИЛА МАГАЗИНУ:\n{rules}"},
    ]
    messages.extend(kept)
    messages.append({"role": "user", "content": user_message})
    return messages, truncated


def _use_response_format() -> bool:
    return os.getenv("LLM_USE_SCHEMA", "1") != "0"


def _call_once(messages: List[Dict[str, str]]) -> Tuple[str, Dict[str, int], float]:
    start = time.time()
    try:
        if _use_response_format():
            response = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                temperature=TEMPERATURE,
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": "AssistantResponse",
                        "schema": output_schema(),
                        "strict": False,
                    },
                },
            )
        else:
            response = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                temperature=TEMPERATURE,
            )
    except APITimeoutError as e:
        raise LLMTimeout("Час очікування вичерпано") from e
    except RateLimitError as e:
        raise LLMRateLimited("Перевищено ліміт запитів") from e
    except AuthenticationError as e:
        raise LLMAuthError("Помилка автентифікації") from e
    except BadRequestError as e:
        logger.warning("BadRequestError: %s; retry without response_format", e)
        if _use_response_format():
            os.environ["LLM_USE_SCHEMA"] = "0"
            return _call_once(messages)
        raise LLMUnavailable(f"Помилка запиту: {e}") from e
    except APIError as e:
        raise LLMUnavailable(f"Сервіс недоступний: {e}") from e

    elapsed = time.time() - start
    raw = response.choices[0].message.content or ""
    usage = {
        "prompt_tokens": response.usage.prompt_tokens,
        "completion_tokens": response.usage.completion_tokens,
        "total_tokens": response.usage.total_tokens,
    }
    return raw, usage, elapsed


def ask(
    history: List[Dict[str, str]],
    user_message: str,
) -> Tuple[AssistantResponse, Dict[str, int], float, bool]:
    messages, truncated = build_messages(history, user_message)

    last_error: Exception | None = None
    total_elapsed = 0.0
    total_usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}

    for attempt in range(1, MAX_ATTEMPTS + 1):
        raw, usage, elapsed = _call_once(messages)
        total_elapsed += elapsed
        for k in total_usage:
            total_usage[k] += usage[k]

        try:
            parsed = validate(raw)
            return parsed, total_usage, total_elapsed, truncated
        except InvalidModelOutput as e:
            last_error = e
            logger.warning(
                "attempt %d/%d: invalid output (%s)", attempt, MAX_ATTEMPTS, e.reason
            )
            if attempt < MAX_ATTEMPTS:
                messages.append({"role": "assistant", "content": raw})
                messages.append({
                    "role": "user",
                    "content": (
                        "Попередня відповідь не пройшла перевірку за схемою. "
                        f"Причина: {e.reason}. Поверни ЛИШЕ валідний JSON за схемою."
                    ),
                })

    raise LLMInvalidOutput(
        f"Модель двічі повернула невалідну відповідь: {last_error}"
    )