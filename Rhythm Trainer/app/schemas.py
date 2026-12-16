from pydantic import BaseModel, Field, field_validator, model_validator
from typing import Literal, Optional

TimeSignature = Literal["2/4", "3/4", "4/4", "6/8"]
Difficulty = Literal["easy", "medium", "hard"]

BAR_BEATS = {"2/4": 2.0, "3/4": 3.0, "4/4": 4.0, "6/8": 3.0}


class Note(BaseModel):
    duration: float = Field(gt=0, le=4)
    accent: bool = False


class RhythmExercise(BaseModel):
    exercise_id: str
    time_signature: TimeSignature
    bpm: int = Field(ge=40, le=200)
    pattern: list[Note]
    bars: Optional[list[list[Note]]] = None
    difficulty: Difficulty
    source: Literal["local", "ai", "mock"]
    adapted: bool = False

    @model_validator(mode="after")
    def validate_pattern(self):
        beats = BAR_BEATS[self.time_signature]
        if self.bars:
            for bar in self.bars:
                total = sum(n.duration for n in bar)
                if abs(total - beats) > 0.01:
                    raise ValueError(f"Сума тривалостей такту {total} не дорівнює {beats}")
        else:
            total = sum(n.duration for n in self.pattern)
            if abs(total - beats) > 0.01:
                raise ValueError(f"Сума тривалостей {total} не дорівнює {beats}")
        return self


class ExerciseRequest(BaseModel):
    difficulty: Difficulty = "medium"
    time_signature: TimeSignature = "4/4"


class SessionRequest(BaseModel):
    exercise_id: str
    accuracy: float = Field(ge=0, le=100)
    time_signature: TimeSignature
    bpm: int = Field(ge=40, le=200)
    duration_seconds: float = Field(gt=0)


class SessionRecord(BaseModel):
    session_id: str
    exercise_id: str
    accuracy: float
    time_signature: str
    bpm: int
    duration_seconds: float
    created_at: str


class ChordPosition(BaseModel):
    string: int
    fret: int
    finger: int


class Chord(BaseModel):
    name: str
    instrument: str
    positions: list[ChordPosition]
    fingering: str


class HealthResponse(BaseModel):
    status: str


class GuideTerm(BaseModel):
    term: str
    definition: str
    category: str


class GuideChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    history: list[dict] = Field(default_factory=list)


class GuideChatResponse(BaseModel):
    answer: str
    source: Literal["ai", "fallback"]