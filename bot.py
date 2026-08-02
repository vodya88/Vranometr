"""
Вранометр 2.0 — развлекательная игра с ИИ-следователем.

ВАЖНО: это ИГРА ДЛЯ РАЗВЛЕЧЕНИЯ. Оба участника должны знать, что это шутка.
Никаких настоящих обвинений, реальных решений или давления всерьёз.

ЗАПУСК:
1. pip install -r requirements.txt
2. Установи ffmpeg (см. README.md)
3. Вставь токены в config.py (BOT_TOKEN и OPENROUTER_API_KEY)
4. python bot.py
"""
import asyncio
import logging
import os
import re
import uuid

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message

from config import BOT_TOKEN, MAX_VIDEO_DURATION, TEMP_DIR
from video_utils import extract_audio, get_video_duration
from voice_analyzer import analyze_voice
from face_analyzer import analyze_face
from transcriber import transcribe
from openrouter_client import ask_investigator
from investigator_prompt import build_context_message
from scoring import extract_verdict_percent, record_result, get_stats, get_leaderboard

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

os.makedirs(TEMP_DIR, exist_ok=True)

# Состояние по чату (в личке chat.id == user.id, в группе — общий на всех).
# Ключ: chat_id -> {"topic","history","stage","target_username","last_verdict"}
CHAT_STATE = {}


def _new_state():
    return {
        "topic": None, "history": [], "stage": "idle",
        "target_username": None, "last_verdict": 50,
    }


WELCOME_TEXT = (
    "👋 Привет! Я — Вранометр 🕵️, ИИ-следователь для шуточной игры.\n\n"
    "⚠️ Это ИГРА ДЛЯ РАЗВЛЕЧЕНИЯ. Все участники должны знать и быть согласны, "
    "что это шутка.\n\n"
    "Как играть один на один:\n"
    "/case <тема подозрения> — например: /case Подозреваю, что вчера был не дома\n\n"
    "Как играть в группе:\n"
    "/case @username <тема> — допрос конкретного человека на виду у всех\n\n"
    "Дальше подозреваемый шлёт видео-кружок / голосовое / текст с рассказом.\n\n"
    "🎭 /reveal да|нет — раскрыть правду в конце и заработать очки за обман ИИ\n"
    "📊 /stats — твоя статистика\n"
    "🏆 /leaderboard — топ игроков в этом чате\n"
    "🔄 /reset — начать заново"
)


def _strip_verdict_line(text: str) -> tuple:
    """Убирает служебную строку ВЕРДИКТ: NN% из текста, возвращает (чистый_текст, процент)."""
    percent = extract_verdict_percent(text)
    clean = re.sub(r"\n?ВЕРДИКТ:\s*\d{1,3}\s*%\s*$", "", text).strip()
    return clean, percent


@dp.message(CommandStart())
async def on_start(message: Message):
    CHAT_STATE[message.chat.id] = _new_state()
    await message.answer(WELCOME_TEXT)


@dp.message(Command("reset"))
async def on_reset(message: Message):
    CHAT_STATE[message.chat.id] = _new_state()
    await message.answer("Сброшено. Начнём новое дело — используй /case")


@dp.message(Command("case"))
async def on_case(message: Message):
    raw = message.text.replace("/case", "", 1).strip()
    is_group = message.chat.type in ("group", "supergroup")

    target_username = None
    if is_group:
        m = re.match(r"@(\w+)\s+(.*)", raw, re.S)
        if not m:
            await message.answer(
                "В группе укажи, кого допрашиваем: /case @username <тема>\n"
                "Например: /case @vasya Подозреваю, что был не дома, а в баре"
            )
            return
        target_username = m.group(1).lower()
        raw = m.group(2).strip()

    if not raw:
        await message.answer(
            "Опиши суть подозрения после команды, например:\n"
            "/case Подозреваю, что вчера был не дома, а в баре с друзьями"
        )
        return

    state = _new_state()
    state["topic"] = raw
    state["stage"] = "awaiting_video"
    state["target_username"] = target_username
    CHAT_STATE[message.chat.id] = state

    who = f"@{target_username}, ты" if target_username else "Теперь пусть подозреваемый (или ты сам)"
    await message.answer(
        f"🕵️ Дело принято: \"{raw}\"\n\n"
        f"{who} пришли мне видео-кружок / голосовое / текст с рассказом, как всё было. "
        f"До {MAX_VIDEO_DURATION} секунд для видео, лицо крупным планом.\n\n"
        f"⚠️ Это шутка, участвуй только если сам в курсе и согласен на игру."
    )


@dp.message(Command("stats"))
async def on_stats(message: Message):
    stats = get_stats(message.from_user.id)
    if stats["attempts"] == 0:
        await message.answer("Пока нет сыгранных раундов. Сыграй хоть раз и заверши через /reveal!")
        return
    rate = stats["fooled_ai"] / stats["attempts"] * 100
    await message.answer(
        f"📊 Статистика {message.from_user.first_name}:\n"
        f"Раундов сыграно: {stats['attempts']}\n"
        f"Обманул ИИ: {stats['fooled_ai']} раз ({rate:.0f}%)"
    )


@dp.message(Command("leaderboard"))
async def on_leaderboard(message: Message):
    rows = get_leaderboard()
    if not rows:
        await message.answer("Пока никто не завершал раунды через /reveal. Будь первым!")
        return
    lines = ["🏆 Топ мастеров покерфейса:\n"]
    medals = ["🥇", "🥈", "🥉"]
    for i, (name, attempts, fooled) in enumerate(rows):
        medal = medals[i] if i < 3 else f"{i+1}."
        rate = fooled / attempts * 100 if attempts else 0
        lines.append(f"{medal} {name} — {fooled}/{attempts} ({rate:.0f}%)")
    await message.answer("\n".join(lines))


@dp.message(Command("reveal"))
async def on_reveal(message: Message):
    state = CHAT_STATE.get(message.chat.id)
    if not state or state["stage"] != "active":
        await message.answer("Сначала сыграй раунд (/case + видео/голос/текст), потом раскрывай правду 🙂")
        return

    answer = message.text.replace("/reveal", "", 1).strip().lower()
    if answer not in ("да", "нет"):
        await message.answer("Уточни: /reveal да (я реально врал) или /reveal нет (был честен)")
        return

    actually_lied = answer == "да"
    ai_percent = state["last_verdict"]
    stats = record_result(message.from_user.id, message.from_user.first_name, ai_percent, actually_lied)

    fooled = (actually_lied and ai_percent < 50) or (not actually_lied and ai_percent >= 50)
    if fooled:
        verdict_line = f"🏆 Ты обманул Вранометр! Он думал на {ai_percent}%, а ты {'врал' if actually_lied else 'был честен'}."
    else:
        verdict_line = f"🕵️ Вранометр тебя раскусил! Он был на {ai_percent}% прав."

    rate = stats["fooled_ai"] / stats["attempts"] * 100
    await message.answer(
        f"{verdict_line}\n\n"
        f"📊 Твой счёт: {stats['fooled_ai']}/{stats['attempts']} обманов ИИ ({rate:.0f}%)\n\n"
        f"Хочешь реванш? /case — новое дело!"
    )
    CHAT_STATE[message.chat.id] = _new_state()


def _is_relevant_sender(state: dict, message: Message) -> bool:
    """В группе реагируем только на того, кого назвали в /case (если назвали)."""
    if message.chat.type not in ("group", "supergroup"):
        return True
    if not state.get("target_username"):
        return True
    sender = (message.from_user.username or "").lower()
    return sender == state["target_username"]


async def _respond_and_update(message: Message, state: dict, context_msg: str, status_msg):
    reply_text = await asyncio.to_thread(ask_investigator, state["history"], context_msg)
    clean_text, percent = _strip_verdict_line(reply_text)
    state["last_verdict"] = percent

    state["history"].append({"role": "user", "content": context_msg})
    state["history"].append({"role": "assistant", "content": reply_text})

    footer = f"\n\n📊 Текущий вердикт: {percent}% вранья · /reveal да|нет — раскрыть правду"
    await status_msg.edit_text(clean_text + footer)


@dp.message(F.video | F.video_note)
async def on_video(message: Message):
    chat_id = message.chat.id
    state = CHAT_STATE.setdefault(chat_id, _new_state())

    if state["stage"] == "idle":
        if message.chat.type == "private":
            await message.answer("Сначала опиши дело командой /case 🙂")
        return

    if not _is_relevant_sender(state, message):
        return

    file_id = message.video.file_id if message.video else message.video_note.file_id
    session_id = str(uuid.uuid4())[:8]
    video_path = os.path.join(TEMP_DIR, f"{session_id}.mp4")
    audio_path = os.path.join(TEMP_DIR, f"{session_id}.wav")

    status_msg = await message.answer("📥 Принял видео, начинаю разбор...")

    try:
        file = await bot.get_file(file_id)
        await bot.download_file(file.file_path, destination=video_path)

        duration = get_video_duration(video_path)
        if duration > MAX_VIDEO_DURATION:
            await status_msg.edit_text(
                f"⏱ Видео длиннее {MAX_VIDEO_DURATION} сек ({duration:.0f} сек). Пришли покороче."
            )
            return

        await status_msg.edit_text("🎙️ Слушаю голос и расшифровываю рассказ...")
        audio_ok = extract_audio(video_path, audio_path)
        voice_result = analyze_voice(audio_path) if audio_ok else _empty_voice()
        transcript = transcribe(audio_path) if audio_ok else ""

        await status_msg.edit_text("👀 Слежу за лицом и жестами...")
        face_result = await asyncio.to_thread(analyze_face, video_path)

        if face_result["face_detected_ratio"] < 0.3:
            await status_msg.edit_text(
                "😕 Плохо видно лицо на видео (ракурс/освещение). Попробуй ещё раз, лицо покрупнее."
            )
            return

        await status_msg.edit_text("🧠 Формулирую вопросы...")

        context_msg = build_context_message(voice_result, face_result, transcript)
        if state["stage"] == "awaiting_video":
            context_msg = f"ТЕМА ДЕЛА (в чём подозревают человека): {state['topic']}\n\n{context_msg}"
            state["stage"] = "active"

        await _respond_and_update(message, state, context_msg, status_msg)

    except Exception as e:
        logger.exception("Ошибка обработки видео")
        await status_msg.edit_text(f"💥 Что-то сломалось: {e}")
    finally:
        for p in (video_path, audio_path):
            if os.path.exists(p):
                os.remove(p)


@dp.message(F.voice)
async def on_voice(message: Message):
    chat_id = message.chat.id
    state = CHAT_STATE.setdefault(chat_id, _new_state())

    if state["stage"] == "idle":
        if message.chat.type == "private":
            await message.answer("Сначала опиши дело командой /case 🙂")
        return

    if not _is_relevant_sender(state, message):
        return

    session_id = str(uuid.uuid4())[:8]
    audio_path = os.path.join(TEMP_DIR, f"{session_id}.ogg")

    status_msg = await message.answer("🎙️ Принял голосовое, слушаю...")

    try:
        file = await bot.get_file(message.voice.file_id)
        await bot.download_file(file.file_path, destination=audio_path)

        voice_result = analyze_voice(audio_path)
        transcript = transcribe(audio_path)

        await status_msg.edit_text("🧠 Формулирую вопросы...")

        context_msg = build_context_message(voice_result, None, transcript)
        if state["stage"] == "awaiting_video":
            context_msg = f"ТЕМА ДЕЛА (в чём подозревают человека): {state['topic']}\n\n{context_msg}"
            state["stage"] = "active"

        await _respond_and_update(message, state, context_msg, status_msg)

    except Exception as e:
        logger.exception("Ошибка обработки голосового")
        await status_msg.edit_text(f"💥 Что-то сломалось: {e}")
    finally:
        if os.path.exists(audio_path):
            os.remove(audio_path)


@dp.message(F.text)
async def on_text(message: Message):
    chat_id = message.chat.id
    state = CHAT_STATE.setdefault(chat_id, _new_state())

    if state["stage"] == "idle":
        if message.chat.type == "private":
            await message.answer("Сначала начни дело командой /case, например:\n"
                                  "/case Подозреваю, что вчера был не дома")
        return

    if not _is_relevant_sender(state, message):
        return

    status_msg = await message.answer("🧠 Думаю над ответом...")
    try:
        user_message = message.text
        if state["stage"] == "awaiting_video":
            user_message = (
                f"ТЕМА ДЕЛА (в чём подозревают человека): {state['topic']}\n\n"
                f"Подозреваемый прислал текстовое показание (без голоса и видео):\n"
                f"\"{message.text}\"\n\n"
                f"Отреагируй в своём характере. Данных по голосу/лицу нет — "
                f"можешь по-доброму подколоть за то, что решил отделаться текстом вместо видео 😏."
            )
            state["stage"] = "active"

        await _respond_and_update(message, state, user_message, status_msg)
    except Exception as e:
        logger.exception("Ошибка при обращении к ИИ")
        await status_msg.edit_text(f"💥 Что-то сломалось: {e}")


def _empty_voice():
    return {
        "duration": 0, "pause_count": 0, "max_pause": 0, "avg_pause": 0,
        "speech_rate": 0, "pitch_variability": 0, "pitch_mean": 0, "volume_jumps": 0,
    }


async def main():
    logger.info("Вранометр 2.0 запущен, жду команды /case...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
