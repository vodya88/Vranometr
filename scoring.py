"""
Простое хранение статистики "Обмани ИИ" — кто и сколько раз обманул следователя.
Данные хранятся в JSON-файле рядом с ботом (переживают перезапуск, в отличие
от USER_STATE, которое живёт только в памяти).
"""
import json
import os
import re

SCORES_FILE = "scores.json"


def _load() -> dict:
    if not os.path.exists(SCORES_FILE):
        return {}
    try:
        with open(SCORES_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def _save(data: dict):
    with open(SCORES_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def extract_verdict_percent(text: str) -> int:
    """Достаёт число из строки 'ВЕРДИКТ: NN%' в конце ответа следователя."""
    match = re.search(r"ВЕРДИКТ:\s*(\d{1,3})\s*%", text)
    if match:
        return max(0, min(100, int(match.group(1))))
    return 50  # если модель забыла формат — считаем нейтральным


def record_result(user_id: int, name: str, ai_percent: int, actually_lied: bool) -> dict:
    """
    Фиксирует результат раунда. Возвращает актуальную статистику пользователя.
    'Обманул ИИ' засчитывается, если человек реально врал, а бот дал < 50%,
    ИЛИ человек был честен, а бот дал >= 50% (то есть бот ошибся в обе стороны).
    """
    data = _load()
    key = str(user_id)
    stats = data.get(key, {"name": name, "attempts": 0, "fooled_ai": 0})
    stats["name"] = name  # обновляем на случай смены имени

    fooled = (actually_lied and ai_percent < 50) or (not actually_lied and ai_percent >= 50)

    stats["attempts"] += 1
    if fooled:
        stats["fooled_ai"] += 1

    data[key] = stats
    _save(data)
    return stats


def get_stats(user_id: int) -> dict:
    data = _load()
    return data.get(str(user_id), {"name": "?", "attempts": 0, "fooled_ai": 0})


def get_leaderboard(limit: int = 10) -> list:
    data = _load()
    rows = [
        (v["name"], v["attempts"], v["fooled_ai"])
        for v in data.values() if v["attempts"] > 0
    ]
    rows.sort(key=lambda r: (r[2] / r[1] if r[1] else 0, r[2]), reverse=True)
    return rows[:limit]
