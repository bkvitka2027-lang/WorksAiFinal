import uuid
import random
from app.providers.base import BaseExerciseProvider
from app.schemas import RhythmExercise, Note

PATTERNS = {
    "2/4": {
        "easy": [[1.0, 1.0]],
        "medium": [[0.5, 0.5, 1.0], [1.0, 0.5, 0.5]],
        "hard": [[0.25, 0.25, 0.5, 0.5, 0.5], [0.5, 0.25, 0.25, 0.5, 0.5]],
    },
    "3/4": {
        "easy": [[1.0, 1.0, 1.0]],
        "medium": [[1.5, 0.5, 1.0], [0.5, 0.5, 1.0, 1.0]],
        "hard": [[0.5, 0.5, 0.5, 0.5, 1.0], [0.25, 0.25, 0.5, 0.5, 0.5, 0.5, 0.5]],
    },
    "4/4": {
        "easy": [[1.0, 1.0, 1.0, 1.0]],
        "medium": [[1.0, 0.5, 0.5, 1.0, 1.0], [0.5, 0.5, 1.0, 1.0, 1.0]],
        "hard": [[0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5], [0.25, 0.25, 0.5, 0.5, 1.0, 1.0, 0.5]],
    },
    "6/8": {
        "easy": [[1.0, 1.0, 1.0]],
        "medium": [[0.5, 0.5, 0.5, 0.5, 1.0], [1.0, 0.5, 0.5, 1.0]],
        "hard": [[0.25, 0.25, 0.5, 0.5, 0.5, 0.5, 0.5], [0.5, 0.25, 0.25, 0.5, 0.5, 1.0]],
    },
}

BPM_RANGES = {"easy": (60, 80), "medium": (80, 110), "hard": (100, 140)}


class LocalProvider(BaseExerciseProvider):
    def generate(self, difficulty: str, time_signature: str) -> RhythmExercise:
        beats = {"2/4": 2.0, "3/4": 3.0, "4/4": 4.0, "6/8": 3.0}[time_signature]
        variants = PATTERNS[time_signature][difficulty]
        chosen1 = random.choice(variants)
        chosen2 = random.choice(variants)

        def make_bar(chosen):
            pattern = [Note(duration=d, accent=(i == 0)) for i, d in enumerate(chosen)]
            total = sum(n.duration for n in pattern)
            if abs(total - beats) > 0.01:
                pattern[-1] = Note(
                    duration=pattern[-1].duration + (beats - total),
                    accent=pattern[-1].accent,
                )
            return pattern

        bars = [make_bar(chosen1), make_bar(chosen2)]
        bpm_min, bpm_max = BPM_RANGES[difficulty]
        return RhythmExercise(
            exercise_id=str(uuid.uuid4()),
            time_signature=time_signature,
            bpm=random.randint(bpm_min, bpm_max),
            pattern=[n for bar in bars for n in bar],
            bars=bars,
            difficulty=difficulty,
            source="local",
        )