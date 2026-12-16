from pydantic import BaseModel, Field, ValidationError
from typing import Optional, Literal, Any, Dict
import json


class AssistantResponse(BaseModel):
    answer_text: str = Field(
        min_length=1,
        max_length=2000,
        description="Текст відповіді для клієнта",
    )
    topic: Literal["return", "delivery", "payment", "other", "unknown"] = Field(
        description="Тема звернення"
    )
    based_on_rules: bool = Field(
        description="Чи відповідь ґрунтується на правилах"
    )
    needs_clarification: bool = Field(
        description="Чи потрібне уточнення"
    )
    escalate_to_operator: bool = Field(
        description="Чи передати оператору"
    )
    order_number: Optional[str] = Field(
        default=None,
        pattern=r"^[A-Za-z0-9\-]{3,32}$",
        description="Номер замовлення, якщо названий",
    )


class InvalidModelOutput(Exception):
    def __init__(self, raw: str, reason: str):
        self.raw = raw
        self.reason = reason
        super().__init__(f"Invalid model output: {reason}")


def output_schema() -> Dict[str, Any]:
    return AssistantResponse.model_json_schema()


def validate(raw: str) -> AssistantResponse:
    if not isinstance(raw, str) or not raw.strip():
        raise InvalidModelOutput(raw or "", "empty response")

    text = raw.strip()

    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise InvalidModelOutput(raw, f"not JSON: {e}") from e

    try:
        return AssistantResponse.model_validate(data)
    except ValidationError as e:
        raise InvalidModelOutput(raw, f"schema mismatch: {e.errors()[0]}") from e