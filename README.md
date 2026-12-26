English Vocabulary Learning Ecosystem MVP
A minimal working MVP for an English vocabulary learning ecosystem:

a browser extension adds a selected word via the context menu;

a FastAPI backend receives the word and fetches its definition;

the word is saved to SQLite;

a Telegram bot sends a notification about the new word.

Project Structure
extension/ — extension for Chrome / Yandex Browser

backend/ — API, Telegram bot, and SQLite database

1. Telegram Bot Setup
Open @BotFather in Telegram.

Run the /newbot command.

Copy the bot token.

Find your chat_id:

send /start to the bot;

retrieve your chat_id via any convenient method, such as getUpdates.

Open backend/main.py.

Replace the placeholder values in these constants:

BOT_TOKEN

YOUR_TELEGRAM_CHAT_ID

2. Backend Dependencies Installation
Open a terminal in the project folder and run:

cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
3. Running the Backend
From the backend directory, run:

uvicorn main:app --host 127.0.0.1 --port 8000
Once started:

the words.db database will be created;

FastAPI will listen on http://127.0.0.1:8000;

the Telegram bot will start polling in the same process.

4. Loading the Extension in Chrome or Yandex Browser
Open the extensions page:

Chrome: chrome://extensions

Yandex Browser: browser://extensions

Enable Developer mode.

Click Load unpacked.

Select the extension folder.

5. How to Use
Make sure the backend is running.

Highlight an English word on any webpage.

Right-click.

Select Add to my dictionary.

The extension sends the word to the backend.

The backend:

fetches the definition and synonyms from dictionaryapi.dev;

saves the word to SQLite;

sends a message to Telegram.

Telegram Message Format
The bot sends a message roughly in this format:

📘 New word added

🔤 Word: example

📖 Definition: a thing characteristic of its kind

🧠 Synonyms: sample, instance

Troubleshooting
If the word is not found in the dictionary, the API returns 404 Word not found.

If the backend is not running, the extension cannot send the request.

If the token or chat_id is incorrect, saving to the database will still succeed, but sending to Telegram will fail.

Quick Verification
You can test the API manually:

curl -X POST http://127.0.0.1:8000/add-word ^
  -H "Content-Type: application/json" ^
  -d "{\"word\":\"example\"}"
