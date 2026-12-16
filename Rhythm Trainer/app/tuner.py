import math
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter()

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

TUNINGS = {
    "guitar": [("E2", 82.41), ("A2", 110.0), ("D3", 146.83), ("G3", 196.0), ("B3", 246.94), ("E4", 329.63)],
    "bass": [("E1", 41.2), ("A1", 55.0), ("D2", 73.42), ("G2", 98.0)],
    "ukulele": [("G4", 392.0), ("C4", 261.63), ("E4", 329.63), ("A4", 440.0)],
    "violin": [("G3", 196.0), ("D4", 293.66), ("A4", 440.0), ("E5", 659.25)],
    "cello": [("C2", 65.41), ("G2", 98.0), ("D3", 146.83), ("A3", 220.0)],
    "flute": [("C4", 261.63), ("D4", 293.66), ("E4", 329.63), ("F4", 349.23)],
    "clarinet": [("E3", 164.81), ("Bb3", 233.08), ("F4", 349.23), ("C5", 523.25)],
    "trumpet": [("F#3", 185.0), ("Bb3", 233.08), ("D4", 293.66), ("F4", 349.23)],
    "saxophone": [("Bb3", 233.08), ("Eb4", 311.13), ("Ab4", 415.3), ("C5", 523.25)],
    "tuba": [("Bb0", 29.14), ("C2", 65.41), ("D2", 73.42), ("F2", 87.31)],
    "baritone": [("Bb1", 58.27), ("C2", 65.41), ("D2", 73.42), ("F2", 87.31)],
}


class NoteInfo(BaseModel):
    name: str
    frequency: float


class TuningInfo(BaseModel):
    instrument: str
    strings: list[NoteInfo]


@router.get("/api/tuner/tunings")
def get_tunings():
    return [
        {"instrument": k, "strings": [{"name": n, "frequency": f} for n, f in v]}
        for k, v in TUNINGS.items()
    ]


@router.get("/api/tuner/tuning/{instrument}", response_model=TuningInfo)
def get_tuning(instrument: str):
    if instrument not in TUNINGS:
        raise HTTPException(status_code=404, detail=f"Невідомий інструмент: {instrument}")
    return TuningInfo(
        instrument=instrument,
        strings=[NoteInfo(name=n, frequency=f) for n, f in TUNINGS[instrument]],
    )


@router.get("/api/tuner/note")
def freq_to_note(freq: float):
    if freq <= 0:
        return {"note": "?", "octave": 0, "cents": 0, "closest": None}
    midi = 69 + 12 * math.log2(freq / 440.0)
    midi_round = round(midi)
    note_idx = midi_round % 12
    octave = midi_round // 12 - 1
    note_name = NOTE_NAMES[note_idx]
    closest_freq = 440.0 * (2 ** ((midi_round - 69) / 12))
    cents = round(1200 * math.log2(freq / closest_freq), 1)
    return {
        "note": note_name,
        "octave": octave,
        "cents": cents,
        "closest": round(closest_freq, 2),
    }