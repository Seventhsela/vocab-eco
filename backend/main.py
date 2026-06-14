import asyncio
import random
from contextlib import asynccontextmanager

import httpx
from aiogram import Bot, Dispatcher, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
import os

from database import (
    add_word,
    delete_word,
    get_random_definitions,
    get_random_word,
    get_recent_words,
    get_today_count,
    get_word_count,
    init_db,
)


load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
YOUR_TELEGRAM_CHAT_ID = int(os.getenv("TELEGRAM_CHAT_ID", "0"))
QUIZ_INTERVAL_HOURS = 2

router = Router()
dispatcher = Dispatcher()
dispatcher.include_router(router)


class WordRequest(BaseModel):
    word: str


class TranslateRequest(BaseModel):
    text: str


class SaveWordRequest(BaseModel):
    word: str | None = None
    original: str | None = None
    translation: str | None = None
    definition: str | None = None
    synonyms: str | None = None
    transcription: str | None = None
    examples: list[str] | None = None


class AddWordStates(StatesGroup):
    waiting_for_word = State()
    waiting_for_definition = State()
    waiting_for_synonyms = State()


@router.message(CommandStart())
async def start_handler(message: Message) -> None:
    await message.answer(
        "Привет! Я помогу сохранять английские слова из браузера в твой словарь.\n\n"
        "Доступные команды:\n"
        "📝 Добавить слово — /add\n"
        "📚 Последние слова — /list\n"
        "📖 Весь словарь — /dict\n"
        "🧠 Квиз — /quiz\n"
        "📊 Статистика — /stats"
    )


async def fetch_word_data(word: str) -> tuple[str, str]:
    url = f"https://api.dictionaryapi.dev/api/v2/entries/en/{word}"
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.get(url)

    if response.status_code == 404:
        raise HTTPException(status_code=404, detail="Word not found")

    response.raise_for_status()
    payload = response.json()

    if not payload or not isinstance(payload, list):
        return "", ""

    meanings = payload[0].get("meanings", [])
    if not meanings:
        return "", ""

    first_meaning = meanings[0]
    definitions = first_meaning.get("definitions", [])
    definition = ""
    if definitions:
        definition = definitions[0].get("definition", "") or ""

    synonyms_list = first_meaning.get("synonyms", []) or []
    if not synonyms_list and definitions:
        synonyms_list = definitions[0].get("synonyms", []) or []

    synonyms = ", ".join(synonyms_list)
    return definition, synonyms


async def fetch_translation_data(text: str) -> dict:
    normalized_text = text.strip()
    if not normalized_text:
        raise HTTPException(status_code=400, detail="Text is required")

    definition, synonyms = await fetch_word_data(normalized_text)
    translation = definition or synonyms or "Перевод не найден"
    return {
        "original": normalized_text,
        "translation": translation,
        "definition": definition,
        "synonyms": synonyms,
        "transcription": "",
        "examples": [],
    }


def build_skip_keyboard(action: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Пропустить", callback_data=action)]
        ]
    )


def format_word_card(word: str, definition: str, synonyms: str) -> str:
    return (
        "📘 Карточка слова\n"
        f"🔤 Слово: {word}\n"
        f"📖 Определение: {definition or 'Не найдено'}\n"
        f"🧠 Синонимы: {synonyms or 'Нет'}"
    )


def build_quiz_keyboard(options: list[str], correct_index: int, word_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=option,
                    callback_data=f"quiz:{word_id}:{index}:{correct_index}",
                )
            ]
            for index, option in enumerate(options)
        ]
    )


async def send_quiz_question(target: Message, prefix: str = "") -> None:
    total_words = get_word_count()
    if total_words < 4:
        await target.answer("Для квиза нужно минимум 4 слова в словаре. Добавь ещё немного слов.")
        return

    word_entry = get_random_word()
    if not word_entry:
        await target.answer("Словарь пока пуст.")
        return

    correct_definition = word_entry["definition"] or "Определение отсутствует"
    wrong_definitions = get_random_definitions(word_entry["word"], 3)
    if len(wrong_definitions) < 3:
        await target.answer("Для квиза нужно больше слов с определениями.")
        return

    options = wrong_definitions + [correct_definition]
    random.shuffle(options)
    correct_index = options.index(correct_definition)

    text = (
        f"{prefix}🧠 Квиз\n"
        f"Какое определение подходит к слову: {word_entry['word']}?"
    )
    await target.answer(
        text,
        reply_markup=build_quiz_keyboard(options, correct_index, word_entry["id"]),
    )


def is_daytime() -> bool:
    from datetime import datetime, timezone, timedelta
    tz = timezone(timedelta(hours=5))  # UTC+5 Казахстан
    hour = datetime.now(tz).hour
    return 8 <= hour < 23


async def run_periodic_word_reminder(bot: Bot) -> None:
    while True:
        await asyncio.sleep(60 * 60)
        if not is_daytime():
            continue
        try:
            word_entry = get_random_word()
            if not word_entry:
                continue
            await bot.send_message(
                YOUR_TELEGRAM_CHAT_ID,
                f"📖 Слово часа\n\n"
                f"🔤 *{word_entry['word']}*\n"
                f"📖 {word_entry['definition'] or 'Определение отсутствует'}\n"
                f"🧠 Синонимы: {word_entry['synonyms'] or 'Нет'}",
                parse_mode="Markdown",
            )
        except Exception:
            continue


async def run_periodic_quiz(bot: Bot) -> None:
    while True:
        await asyncio.sleep(QUIZ_INTERVAL_HOURS * 60 * 60)
        if not is_daytime():
            continue
        try:
            total_words = get_word_count()
            if total_words < 4:
                continue
            word_entry = get_random_word()
            if not word_entry:
                continue
            correct_definition = word_entry["definition"] or "Определение отсутствует"
            wrong_definitions = get_random_definitions(word_entry["word"], 3)
            if len(wrong_definitions) < 3:
                continue
            options = wrong_definitions + [correct_definition]
            random.shuffle(options)
            correct_index = options.index(correct_definition)
            await bot.send_message(
                YOUR_TELEGRAM_CHAT_ID,
                f"⏰ Время для квиза!\n🧠 Какое определение подходит к слову: {word_entry['word']}?",
                reply_markup=build_quiz_keyboard(options, correct_index, word_entry["id"]),
            )
        except Exception:
            continue


@router.message(Command("add"))
async def add_command_handler(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(AddWordStates.waiting_for_word)
    await message.answer("Введите слово, которое хотите добавить.")


@router.message(AddWordStates.waiting_for_word)
async def add_word_step(message: Message, state: FSMContext) -> None:
    word = message.text.strip() if message.text else ""
    if not word:
        await message.answer("Пожалуйста, введите непустое слово.")
        return

    await state.update_data(word=word)
    await state.set_state(AddWordStates.waiting_for_definition)
    await message.answer(
        "Теперь введите дефиницию слова или нажмите «Пропустить».",
        reply_markup=build_skip_keyboard("skip_definition"),
    )


@router.callback_query(AddWordStates.waiting_for_definition, lambda callback: callback.data == "skip_definition")
async def skip_definition_handler(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    word = data["word"]
    try:
        definition, synonyms = await fetch_word_data(word)
    except Exception:
        definition, synonyms = "", ""

    await state.update_data(definition=definition, fetched_synonyms=synonyms)
    await state.set_state(AddWordStates.waiting_for_synonyms)
    await callback.message.answer(
        "Введите синонимы через запятую или нажмите «Пропустить».",
        reply_markup=build_skip_keyboard("skip_synonyms"),
    )
    await callback.answer("Дефиниция получена автоматически.")


@router.message(AddWordStates.waiting_for_definition)
async def add_definition_step(message: Message, state: FSMContext) -> None:
    definition = message.text.strip() if message.text else ""
    if not definition:
        await message.answer("Пожалуйста, введите дефиницию или нажмите «Пропустить».")
        return

    await state.update_data(definition=definition)
    await state.set_state(AddWordStates.waiting_for_synonyms)
    await message.answer(
        "Введите синонимы через запятую или нажмите «Пропустить».",
        reply_markup=build_skip_keyboard("skip_synonyms"),
    )


@router.callback_query(AddWordStates.waiting_for_synonyms, lambda callback: callback.data == "skip_synonyms")
async def skip_synonyms_handler(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    word = data["word"]
    definition = data.get("definition", "")
    synonyms = ""
    add_word(word, definition, synonyms)
    await state.clear()
    await callback.message.answer(format_word_card(word, definition, synonyms))
    await callback.answer("Синонимы пропущены.")


@router.message(AddWordStates.waiting_for_synonyms)
async def add_synonyms_step(message: Message, state: FSMContext) -> None:
    synonyms = message.text.strip() if message.text else ""
    data = await state.get_data()
    word = data["word"]
    definition = data.get("definition", "")
    add_word(word, definition, synonyms)
    await state.clear()
    await message.answer(format_word_card(word, definition, synonyms))


def build_delete_keyboard(word_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🗑 Удалить", callback_data=f"delete:{word_id}")]
        ]
    )


@router.message(Command("list"))
async def list_handler(message: Message) -> None:
    words = get_recent_words(10)
    total = get_word_count()
    if not words:
        await message.answer("Словарь пока пуст.")
        return

    header = f"📚 *Последние 10 слов* \\(всего в словаре: {total}\\)\n"
    await message.answer(header, parse_mode="MarkdownV2")

    for index, item in enumerate(words, start=1):
        word = item["word"]
        definition = item["definition"] or "Без дефиниции"
        synonyms = item["synonyms"] or ""

        def esc(text: str) -> str:
            for ch in r"\_*[]()~`>#+-=|{}.!":
                text = text.replace(ch, f"\\{ch}")
            return text

        text = f"{index}\\. *{esc(word)}*\n_{esc(definition)}_"
        if synonyms:
            text += f"\n🔗 {esc(synonyms)}"

        await message.answer(
            text,
            parse_mode="MarkdownV2",
            reply_markup=build_delete_keyboard(item["id"]),
        )


@router.callback_query(lambda callback: callback.data and callback.data.startswith("delete:"))
async def delete_word_handler(callback: CallbackQuery) -> None:
    word_id = int(callback.data.split(":")[1])
    recent_words = get_recent_words(1000)
    word_entry = next((item for item in recent_words if item["id"] == word_id), None)
    word_name = word_entry["word"] if word_entry else "слово"

    success = delete_word(word_id)
    if success:
        await callback.message.edit_text(f"🗑 *{word_name}* удалено из словаря\\.", parse_mode="MarkdownV2")
    else:
        await callback.answer("Слово уже удалено или не найдено.", show_alert=True)
    await callback.answer()


@router.message(Command("quiz"))
async def quiz_handler(message: Message) -> None:
    await send_quiz_question(message)


DICT_PAGE_SIZE = 10


def build_dict_keyboard(page: int, total: int) -> InlineKeyboardMarkup:
    total_pages = (total + DICT_PAGE_SIZE - 1) // DICT_PAGE_SIZE
    buttons = []
    row = []
    if page > 0:
        row.append(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"dict:{page - 1}"))
    if page < total_pages - 1:
        row.append(InlineKeyboardButton(text="Вперёд ➡️", callback_data=f"dict:{page + 1}"))
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text=f"{page + 1} / {total_pages}", callback_data="dict:noop")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def format_dict_page(words: list, page: int, total: int) -> str:
    def esc(text: str) -> str:
        for ch in r"\_*[]()~`>#+-=|{}.!":
            text = text.replace(ch, f"\\{ch}")
        return text

    total_pages = (total + DICT_PAGE_SIZE - 1) // DICT_PAGE_SIZE
    start = page * DICT_PAGE_SIZE
    lines = [f"📖 *Словарь* \\| Страница {page + 1} из {total_pages} \\| Всего: {total}\n"]

    for i, item in enumerate(words, start=start + 1):
        word = esc(item["word"])
        definition = esc(item["definition"] or "Без дефиниции")
        line = f"{i}\\. *{word}*\n_{definition}_"
        if item["synonyms"]:
            line += f"\n🔗 {esc(item['synonyms'])}"
        lines.append(line)

    return "\n\n".join(lines)


@router.message(Command("dict"))
async def dict_handler(message: Message) -> None:
    total = get_word_count()
    if total == 0:
        await message.answer("Словарь пока пуст.")
        return

    words = get_recent_words(1000)
    words_sorted = list(reversed(words))
    page_words = words_sorted[:DICT_PAGE_SIZE]
    text = format_dict_page(page_words, 0, total)
    await message.answer(text, parse_mode="MarkdownV2", reply_markup=build_dict_keyboard(0, total))


@router.callback_query(lambda callback: callback.data and callback.data.startswith("dict:"))
async def dict_page_handler(callback: CallbackQuery) -> None:
    action = callback.data.split(":")[1]
    if action == "noop":
        await callback.answer()
        return

    page = int(action)
    total = get_word_count()
    words = get_recent_words(1000)
    words_sorted = list(reversed(words))
    start = page * DICT_PAGE_SIZE
    page_words = words_sorted[start:start + DICT_PAGE_SIZE]
    text = format_dict_page(page_words, page, total)
    await callback.message.edit_text(text, parse_mode="MarkdownV2", reply_markup=build_dict_keyboard(page, total))
    await callback.answer()


@router.callback_query(lambda callback: callback.data and callback.data.startswith("quiz:"))
async def quiz_answer_handler(callback: CallbackQuery) -> None:
    _, word_id, selected_index, correct_index = callback.data.split(":")
    selected_index_int = int(selected_index)
    correct_index_int = int(correct_index)
    recent_words = get_recent_words(1000)
    word_entry = next((item for item in recent_words if item["id"] == int(word_id)), None)
    if not word_entry:
        await callback.answer("Слово для квиза не найдено.", show_alert=True)
        return

    if selected_index_int == correct_index_int:
        await callback.message.answer("✅ Верно! Отличная работа.")
    else:
        await callback.message.answer(
            "❌ Неверно.\n"
            f"Правильный ответ: {word_entry['definition'] or 'Определение отсутствует'}\n\n"
            f"{format_word_card(word_entry['word'], word_entry['definition'], word_entry['synonyms'])}"
        )
    await callback.answer()


@router.message(Command("stats"))
async def stats_handler(message: Message) -> None:
    total = get_word_count()
    today = get_today_count()
    recent_words = get_recent_words(1)
    last_word = recent_words[0]["word"] if recent_words else "Нет данных"
    await message.answer(
        "📊 Статистика\n"
        f"Всего слов в словаре: {total}\n"
        f"Добавлено сегодня: {today}\n"
        f"Последнее добавленное слово: {last_word}"
    )


async def send_telegram_notification(word: str, definition: str, synonyms: str) -> None:
    message_lines = [
        "📘 Новое слово добавлено",
        f"🔤 Слово: {word}",
        f"📖 Определение: {definition or 'Не найдено'}",
        f"🧠 Синонимы: {synonyms or 'Нет'}",
    ]
    bot = Bot(token=BOT_TOKEN)
    try:
        await bot.send_message(YOUR_TELEGRAM_CHAT_ID, "\n".join(message_lines))
    finally:
        await bot.session.close()


async def run_bot_polling() -> None:
    bot = Bot(token=BOT_TOKEN)
    quiz_task = asyncio.create_task(run_periodic_quiz(bot))
    reminder_task = asyncio.create_task(run_periodic_word_reminder(bot))
    try:
        await dispatcher.start_polling(bot)
    finally:
        quiz_task.cancel()
        reminder_task.cancel()
        try:
            await quiz_task
        except asyncio.CancelledError:
            pass
        try:
            await reminder_task
        except asyncio.CancelledError:
            pass
        await bot.session.close()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    polling_task = asyncio.create_task(run_bot_polling())
    try:
        yield
    finally:
        polling_task.cancel()
        try:
            await polling_task
        except asyncio.CancelledError:
            pass


app = FastAPI(lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.post("/add-word")
async def add_word_endpoint(payload: WordRequest):
    normalized_word = payload.word.strip()
    if not normalized_word:
        raise HTTPException(status_code=400, detail="Word is required")

    try:
        definition, synonyms = await fetch_word_data(normalized_word)
    except HTTPException:
        raise
    except httpx.HTTPError as error:
        raise HTTPException(status_code=502, detail="Dictionary API unavailable") from error

    add_word(normalized_word, definition, synonyms)

    try:
        await send_telegram_notification(normalized_word, definition, synonyms)
    except Exception:
        pass

    return {
        "status": "success",
        "word": normalized_word,
        "definition": definition,
        "synonyms": synonyms,
    }


@app.post("/translate")
async def translate_endpoint(payload: TranslateRequest):
    try:
        return await fetch_translation_data(payload.text)
    except HTTPException:
        raise
    except httpx.HTTPError as error:
        raise HTTPException(status_code=502, detail="Dictionary API unavailable") from error


@app.post("/words")
async def save_word_endpoint(payload: SaveWordRequest):
    normalized_word = (payload.word or payload.original or "").strip()
    if not normalized_word:
        raise HTTPException(status_code=400, detail="Word is required")

    definition = (payload.definition or payload.translation or "").strip()
    synonyms = (payload.synonyms or "").strip()

    add_word(normalized_word, definition, synonyms)
    try:
        await send_telegram_notification(normalized_word, definition, synonyms)
    except Exception:
        pass

    return {
        "status": "success",
        "word": normalized_word,
        "definition": definition,
        "synonyms": synonyms,
    }


@app.get("/words")
async def list_words_endpoint(limit: int = Query(default=10, ge=1, le=100)):
    words = get_recent_words(limit)
    return {
        "items": len(words),
        "words": words,
    }
