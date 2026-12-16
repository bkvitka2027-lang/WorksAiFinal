import json
import uuid
import httpx
from app.config import AI_API_KEY, AI_API_URL
from app.providers.base import BaseExerciseProvider
from app.schemas import RhythmExercise, Note, BAR_BEATS

SYSTEM_PROMPT = (
    "Ти — генератор ритмічних вправ для музикантів. "
    "Поверни ЛИШЕ JSON без пояснень у форматі: "
    '{"time_signature": "4/4", "bpm": 90, "bars": [[{"duration": 1.0, "accent": true}]], "difficulty": "medium"}. '
    "Кожен такт у bars — список нот, сума duration якого дорівнює кількості долей у такті: "
    "2/4 -> 2.0, 3/4 -> 3.0, 4/4 -> 4.0, 6/8 -> 3.0 (шість восьмих = три чверті). "
    "duration — у долях (1.0 = чверть, 0.5 = восьма, 0.25 = шістнадцята). "
    "time_signature і difficulty у відповіді мають точно збігатися із запитом."
)

MAX_ATTEMPTS = 2
MODEL = "gemini-3.5-flash-lite"


class AIProvider(BaseExerciseProvider):
    def generate(self, difficulty: str, time_signature: str) -> RhythmExercise:
        if not AI_API_KEY:
            raise ValueError("AI_API_KEY не налаштовано")

        last_error = None
        for _ in range(MAX_ATTEMPTS):
            try:
                return self._generate_once(difficulty, time_signature)
            except Exception as e:
                last_error = e
        raise ValueError(f"AI не змогла згенерувати валідну вправу: {last_error}")

    def _generate_once(self, difficulty: str, time_signature: str) -> RhythmExercise:
        user_prompt = (
            f"Склади вправу складності {difficulty} у розмірі {time_signature}. "
            f"time_signature у відповіді має бути {time_signature}, difficulty — {difficulty}. "
            "Зроби 2 такти."
        )
        payload = {
            "model": MODEL,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.7,
            "response_format": {"type": "json_object"},
        }
        headers = {"Authorization": f"Bearer {AI_API_KEY}", "Content-Type": "application/json"}
        with httpx.Client(timeout=30) as client:
            resp = client.post(AI_API_URL, json=payload, headers=headers)
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]

        data = json.loads(content)

        if data.get("time_signature") != time_signature:
            raise ValueError(
                f"time_signature mismatch: requested {time_signature}, got {data.get('time_signature')}"
            )
        if data.get("difficulty") != difficulty:
            raise ValueError(
                f"difficulty mismatch: requested {difficulty}, got {data.get('difficulty')}"
            )

        bars_raw = data.get("bars")
        if not bars_raw:
            bars_raw = [data["pattern"]]

        bars = [
            [Note(duration=float(n["duration"]), accent=bool(n.get("accent", False))) for n in bar]
            for bar in bars_raw
        ]

        return RhythmExercise(
            exercise_id=str(uuid.uuid4()),
            time_signature=time_signature,
            bpm=int(data["bpm"]),
            bars=bars,
            pattern=[n for bar in bars for n in bar],
            difficulty=difficulty,
            source="ai",
        )