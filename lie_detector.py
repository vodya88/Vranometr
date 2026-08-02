"""
Псевдонаучный движок "детекции лжи" на основе киношных мифов
о голосе и мимике. Никакой реальной науки — только шутки и цифры.
"""
import random

# Нормальные ("спокойные") диапазоны для сравнения
NORMAL_BLINK_RATE = 17          # морганий в минуту у спокойного человека (в среднем)
NORMAL_SPEECH_RATE = 4.0        # "слогов" в секунду
NORMAL_PAUSE_COUNT_PER_MIN = 6


def _clip(value, lo=0, hi=100):
    return max(lo, min(hi, value))


def compute_verdict(voice: dict, face: dict) -> dict:
    score = 0.0
    signals = []

    duration_min = max(voice["duration"] / 60, 0.05)

    # --- 1. Моргания (слишком часто ИЛИ слишком редко — оба варианта "подозрительны") ---
    blink_rate = face["blink_rate_per_min"]
    blink_dev = abs(blink_rate - NORMAL_BLINK_RATE)
    if blink_dev > 5:
        w = min(20, blink_dev * 1.2)
        score += w
        if blink_rate > NORMAL_BLINK_RATE:
            signals.append((w, f"👁 Моргал как стробоскоп на дискотеке — {blink_rate:.0f} раз/мин при норме ~17."))
        else:
            signals.append((w, f"👁 Почти не моргал ({blink_rate:.0f} раз/мин) — либо спокоен как удав, либо репетировал перед зеркалом."))

    # --- 2. Взгляд ("бегающие глаза") ---
    gaze = face["gaze_instability"]
    if gaze > 0.02:
        w = min(18, gaze * 500)
        score += w
        signals.append((w, "🧠 Взгляд бегал туда-сюда сильнее, чем курсор мыши на распродаже."))

    # --- 3. Повороты головы ---
    head = face["head_movement"]
    if head > 0.01:
        w = min(15, head * 400)
        score += w
        signals.append((w, "🔄 Голова крутилась активнее, чем у совы на скидках."))

    # --- 4. Рука у лица ---
    touch = face["hand_touch_ratio"]
    if touch > 0.1:
        w = min(15, touch * 60)
        score += w
        signals.append((w, f"🐽 Рука тянулась к лицу {touch*100:.0f}% времени. Пиноккио бы понял."))

    # --- 5. Темп речи ---
    rate = voice["speech_rate"]
    rate_dev = rate - NORMAL_SPEECH_RATE
    if abs(rate_dev) > 1.0:
        w = min(15, abs(rate_dev) * 6)
        score += w
        if rate_dev > 0:
            signals.append((w, "🎤 Тараторил так, будто досказывает историю до отключения микрофона."))
        else:
            signals.append((w, "🐢 Говорил медленно и с расстановкой — либо честен, либо тщательно подбирает слова."))

    # --- 6. Паузы ---
    pause_rate = voice["pause_count"] / duration_min
    if pause_rate > NORMAL_PAUSE_COUNT_PER_MIN * 1.5:
        w = min(15, (pause_rate - NORMAL_PAUSE_COUNT_PER_MIN) * 1.5)
        score += w
        signals.append((w, f"⏸ Пауз многовато ({voice['pause_count']}) — похоже, грузится Windows перед ответом."))

    if voice["max_pause"] > 2.0:
        w = min(10, voice["max_pause"] * 3)
        score += w
        signals.append((w, f"⏳ Была пауза в {voice['max_pause']:.1f} сек — целая философская пауза перед ответом."))

    # --- 7. Дрожь голоса (изменчивость питча) ---
    if voice["pitch_variability"] > 0.15:
        w = min(15, voice["pitch_variability"] * 60)
        score += w
        signals.append((w, "🎙 Голос дрожал сильнее, чем струны расстроенной гитары."))

    # --- 8. Резкие скачки громкости ---
    if voice["volume_jumps"] > 5:
        w = min(10, voice["volume_jumps"])
        score += w
        signals.append((w, f"🔊 Громкость скакала {voice['volume_jumps']} раз — то шёпот, то крик души."))

    # Немного случайности для "живости" результата (шоу есть шоу)
    score += random.uniform(-4, 4)
    score = _clip(score)

    # Сортируем сигналы по значимости, берём топ-5 для вывода
    signals.sort(key=lambda x: -x[0])
    top_signals = [text for _, text in signals[:5]]

    if not top_signals:
        top_signals = ["🤷 Ничего подозрительного не найдено — либо честен, либо профи высшего уровня."]

    verdict, emoji = _verdict_text(score)

    return {
        "score": round(score, 1),
        "verdict": verdict,
        "emoji": emoji,
        "signals": top_signals,
    }


def _verdict_text(score: float) -> tuple:
    if score < 20:
        return "Скорее всего ЧЕСТЕН", "😇"
    elif score < 40:
        return "Похоже на правду, но есть нюансы", "🙂"
    elif score < 60:
        return "50 на 50, тут не разберёшь", "🤔"
    elif score < 80:
        return "Скорее всего ВРЁТ", "🤥"
    else:
        return "ВРЁТ ПОЛНОСТЬЮ, снимаем погоны", "🚨"
