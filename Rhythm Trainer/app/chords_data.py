from app.schemas import Chord, ChordPosition

GUITAR_CHORDS = {
    "C": {"positions": [(0, -1, 0), (1, 3, 3), (2, 2, 2), (3, 0, 0), (4, 1, 1), (5, 0, 0)], "fingering": "x32010"},
    "G": {"positions": [(0, 3, 3), (1, 2, 2), (2, 0, 0), (3, 0, 0), (4, 0, 0), (5, 3, 4)], "fingering": "320003"},
    "D": {"positions": [(0, -1, 0), (1, -1, 0), (2, 0, 0), (3, 2, 1), (4, 3, 3), (5, 2, 2)], "fingering": "xx0232"},
    "A": {"positions": [(0, -1, 0), (1, 0, 0), (2, 2, 1), (3, 2, 2), (4, 2, 3), (5, 0, 0)], "fingering": "x02220"},
    "E": {"positions": [(0, 0, 0), (1, 2, 2), (2, 2, 3), (3, 1, 1), (4, 0, 0), (5, 0, 0)], "fingering": "022100"},
    "Am": {"positions": [(0, -1, 0), (1, 0, 0), (2, 2, 2), (3, 2, 3), (4, 1, 1), (5, 0, 0)], "fingering": "x02210"},
    "Em": {"positions": [(0, 0, 0), (1, 2, 2), (2, 2, 3), (3, 0, 0), (4, 0, 0), (5, 0, 0)], "fingering": "022000"},
    "Dm": {"positions": [(0, -1, 0), (1, -1, 0), (2, 0, 0), (3, 2, 2), (4, 3, 3), (5, 1, 1)], "fingering": "xx0231"},
}

UKULELE_CHORDS = {
    "C": {"positions": [(0, 0, 0), (1, 0, 0), (2, 0, 0), (3, 3, 3)], "fingering": "0003"},
    "G": {"positions": [(0, 0, 0), (1, 2, 2), (2, 3, 3), (3, 2, 1)], "fingering": "0232"},
    "F": {"positions": [(0, 2, 2), (1, 0, 0), (2, 1, 1), (3, 0, 0)], "fingering": "2010"},
    "Am": {"positions": [(0, 2, 2), (1, 0, 0), (2, 0, 0), (3, 0, 0)], "fingering": "2000"},
    "Em": {"positions": [(0, 0, 0), (1, 2, 2), (2, 3, 3), (3, 0, 0)], "fingering": "0232"},
    "Dm": {"positions": [(0, 1, 1), (1, 2, 2), (2, 2, 3), (3, 0, 0)], "fingering": "1000"},
}


def get_chords(instrument: str) -> list[Chord]:
    data = GUITAR_CHORDS if instrument == "guitar" else UKULELE_CHORDS
    return [
        Chord(
            name=name,
            instrument=instrument,
            positions=[ChordPosition(string=s, fret=f, finger=fi) for s, f, fi in info["positions"]],
            fingering=info["fingering"],
        )
        for name, info in data.items()
    ]