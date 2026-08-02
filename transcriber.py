"""
Распознавание речи из аудио через faster-whisper (локально, без облака).
Модель скачивается один раз при первом запуске и дальше работает офлайн.
"""
from faster_whisper import WhisperModel

_model = None


def _get_model():
    global _model
    if _model is None:
        # "tiny" — самая быстрая модель, компромисс в точности ради скорости на обычном ПК
        _model = WhisperModel("tiny", device="cpu", compute_type="int8")
    return _model


def transcribe(audio_path: str) -> str:
    model = _get_model()
    segments, _ = model.transcribe(audio_path, language="ru")
    return " ".join(segment.text.strip() for segment in segments).strip()
