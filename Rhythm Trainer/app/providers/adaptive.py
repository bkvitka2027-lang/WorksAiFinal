from app.db import get_recent_accuracies


class AdaptiveDifficulty:
    def suggest(self) -> tuple[str, bool]:
        accuracies = get_recent_accuracies(10)
        if not accuracies:
            return "medium", False
        avg = sum(accuracies) / len(accuracies)
        if avg < 60:
            return "easy", True
        if avg > 85:
            return "hard", True
        return "medium", True