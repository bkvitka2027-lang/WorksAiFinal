import uuid
from app.providers.base import BaseExerciseProvider
from app.schemas import RhythmExercise, Note


class MockProvider(BaseExerciseProvider):
    def generate(self, difficulty: str, time_signature: str) -> RhythmExercise:
        beats = {"2/4": 2, "3/4": 3, "4/4": 4, "6/8": 3}[time_signature]
        bar = [Note(duration=1.0, accent=(i == 0)) for i in range(beats)]
        bars = [bar, bar]
        return RhythmExercise(
            exercise_id=str(uuid.uuid4()),
            time_signature=time_signature,
            bpm=90,
            pattern=[n for b in bars for n in b],
            bars=bars,
            difficulty=difficulty,
            source="mock",
        )