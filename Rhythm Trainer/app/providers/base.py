from abc import ABC, abstractmethod
from app.schemas import RhythmExercise

class BaseExerciseProvider(ABC):
    @abstractmethod
    def generate(self, difficulty: str, time_signature: str) -> RhythmExercise:
        pass