"""
Извлечение аудиодорожки из видео через ffmpeg.
Требует установленный ffmpeg (должен быть доступен в PATH).
"""
import subprocess
import cv2


def get_video_duration(video_path: str) -> float:
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
    cap.release()
    return frame_count / fps if fps else 0


def extract_audio(video_path: str, audio_path: str) -> bool:
    """Достаёт mono 16kHz WAV из видео. Возвращает True при успехе."""
    cmd = [
        "ffmpeg", "-y", "-i", video_path,
        "-vn", "-ac", "1", "-ar", "16000",
        "-f", "wav", audio_path,
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=120)
        return result.returncode == 0
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return False
