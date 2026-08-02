"""
Обёртка для вызова OpenRouter (openrouter.ai) — бесплатные модели с припиской :free.
Официальный сайт: https://openrouter.ai — берегись сайтов-клонов с похожим названием.
"""
import requests

from config import OPENROUTER_API_KEY
from investigator_prompt import INVESTIGATOR_SYSTEM_PROMPT

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

# Claude Sonnet 5 через OpenRouter — платная модель (после пополнения баланса).
# Даёт намного более живой, остроумный и стабильный диалог, чем бесплатные модели.
# Если баланс закончится — временно верни MODEL = "openrouter/free"
MODEL = "anthropic/claude-sonnet-5"


def ask_investigator(conversation_history: list, new_user_message: str) -> str:
    """
    conversation_history — список {"role": "user"/"assistant", "content": "..."}
    new_user_message — новое сообщение от "подозреваемого"
    Возвращает текст ответа следователя.
    """
    messages = (
        [{"role": "system", "content": INVESTIGATOR_SYSTEM_PROMPT}]
        + conversation_history
        + [{"role": "user", "content": new_user_message}]
    )

    response = requests.post(
        OPENROUTER_URL,
        headers={
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": MODEL,
            "messages": messages,
            "max_tokens": 350,  # жёсткий потолок длины ответа
            "temperature": 0.9,  # чуть больше живости/юмора
        },
        timeout=120,
    )
    response.raise_for_status()
    data = response.json()
    return data["choices"][0]["message"]["content"]
