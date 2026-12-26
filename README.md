# 📚 English Vocabulary Learning Ecosystem (MVP)
A minimal working ecosystem for learning English words while you browse. Highlight any word on a webpage, save it in one click, and get an instant definition + synonyms straight in your Telegram.

# ✨ How It Works
Browser Extension captures the highlighted word via the right-click context menu.

FastAPI Backend receives the word and fetches its definition and synonyms from dictionaryapi.dev.

SQLite stores the word locally in words.db.

Telegram Bot sends you a clean notification with the new entry.

# 🚀 Setup & Installation
1. Configure the Telegram Bot
Open @BotFather in Telegram and run /newbot.
Copy the bot token.
Get your chat_id (send /start to your new bot, then check getUpdates).
Open backend/main.py and replace the placeholders:
BOT_TOKEN
YOUR_TELEGRAM_CHAT_ID

# 2. Install Backend Dependencies
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

# 3. Run the Backend
From the backend/ folder:
```bash
uvicorn main:app --host 127.0.0.1 --port 8000
```

# 4. Load the Browser Extension
Open the extensions page:
Chrome: chrome://extensions
Yandex Browser: browser://extensions
Enable Developer mode.
Click Load unpacked.
Select the extension/ folder.
