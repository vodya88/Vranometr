"""
Анализ голоса: темп речи, паузы, изменчивость тона (питча), громкость.
Никакой магии — просто сигнальная обработка через librosa,
завёрнутая в "детектор лжи" для развлечения.
"""
import numpy as np
import librosa


def analyze_voice(audio_path: str) -> dict:
    y, sr = librosa.load(audio_path, sr=16000, mono=True)
    duration = len(y) / sr

    if duration < 0.5:
        return _empty_result()

    # --- Пауз(ы): ищем участки тишины (VAD "на коленке" по энергии) ---
    frame_length = 2048
    hop_length = 512
    rms = librosa.feature.rms(y=y, frame_length=frame_length, hop_length=hop_length)[0]
    rms_db = librosa.amplitude_to_db(rms, ref=np.max)

    silence_threshold_db = -35
    is_silence = rms_db < silence_threshold_db

    # Считаем непрерывные участки тишины длиннее 300мс
    frame_time = hop_length / sr
    min_pause_frames = max(1, int(0.3 / frame_time))

    pauses = []
    count = 0
    for silent in is_silence:
        if silent:
            count += 1
        else:
            if count >= min_pause_frames:
                pauses.append(count * frame_time)
            count = 0
    if count >= min_pause_frames:
        pauses.append(count * frame_time)

    pause_count = len(pauses)
    max_pause = max(pauses) if pauses else 0.0
    avg_pause = float(np.mean(pauses)) if pauses else 0.0

    # --- Темп речи: считаем количество "слогов" через пики огибающей ---
    onset_env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop_length)
    onsets = librosa.onset.onset_detect(onset_envelope=onset_env, sr=sr, hop_length=hop_length)
    speech_rate = len(onsets) / duration if duration > 0 else 0  # "слогов" в секунду

    # --- Питч (тон) и его изменчивость (дрожь голоса) ---
    f0, voiced_flag, _ = librosa.pyin(
        y, fmin=librosa.note_to_hz("C2"), fmax=librosa.note_to_hz("C7"), sr=sr
    )
    voiced_f0 = f0[~np.isnan(f0)] if f0 is not None else np.array([])

    if len(voiced_f0) > 5:
        pitch_std = float(np.std(voiced_f0))
        pitch_mean = float(np.mean(voiced_f0))
        pitch_variability = pitch_std / pitch_mean if pitch_mean > 0 else 0
    else:
        pitch_variability = 0.0
        pitch_mean = 0.0

    # --- Громкость: резкие скачки громкости ---
    volume_jumps = int(np.sum(np.abs(np.diff(rms_db)) > 15))

    return {
        "duration": duration,
        "pause_count": pause_count,
        "max_pause": max_pause,
        "avg_pause": avg_pause,
        "speech_rate": speech_rate,
        "pitch_variability": pitch_variability,
        "pitch_mean": pitch_mean,
        "volume_jumps": volume_jumps,
    }


def _empty_result() -> dict:
    return {
        "duration": 0, "pause_count": 0, "max_pause": 0, "avg_pause": 0,
        "speech_rate": 0, "pitch_variability": 0, "pitch_mean": 0, "volume_jumps": 0,
    }
