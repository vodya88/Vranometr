# Установка и запуск

## 1. Python 3.10–3.11
https://www.python.org/downloads/ — отметь "Add Python to PATH" при установке.

## 2. FFmpeg
https://www.gyan.dev/ffmpeg/builds/ (ffmpeg-release-essentials.zip), распакуй, добавь папку `bin` в PATH.
Проверка: `ffmpeg -version` в новом терминале.

## 3. Зависимости
```bash
pip install -r requirements.txt
```

## 4. Токены
```bash
cp config.example.py config.py
```
Впиши в `config.py`:
- **BOT_TOKEN** — от [@BotFather](https://t.me/BotFather) в Telegram (`/newbot`)
- **OPENROUTER_API_KEY** — с [openrouter.ai](https://openrouter.ai) → API Keys

Проверить токен бота:
```bash
curl https://api.telegram.org/bot<ТВОЙ_ТОКЕН>/getMe
```
Должно вернуть `"ok":true`.

## 5. Модель LLM

В `openrouter_client.py` можно выбрать любую модель из каталога OpenRouter:
- Бесплатно (нестабильное качество): `openrouter/free`
- Платно, рекомендуется: `anthropic/claude-sonnet-5`

## 6. Запуск
```bash
python bot.py
```

## Частые проблемы (Windows)

### `TelegramNetworkError` / зависание на подключении
Если ты в регионе с ограничениями доступа к Telegram API — нужен VPN в **TUN/VPN-режиме** (не "только системный прокси" — иначе консоль/Python не увидит VPN), запущенный **от имени администратора**.

### `ModuleNotFoundError: No module named 'pkg_resources'`
Известная проблема при сборке `openai-whisper` из исходников на новых версиях pip. Решение уже в `requirements.txt` — используется `faster-whisper` вместо `openai-whisper` (не требует сборки).

### `failed to start background core` (для VPN-клиентов типа Hiddify)
Обычно означает нехватку прав администратора для создания виртуального сетевого адаптера. Запусти VPN-клиент от имени администратора.

### Модель OpenRouter выдаёт 404
Конкретные `:free` модели на OpenRouter часто переименовывают/убирают. Используй `openrouter/free` (автоматический роутер) как самый стабильный вариант, либо проверь актуальный список на [openrouter.ai/models](https://openrouter.ai/models).
