"""
Telegram AI Bot - Ассистент похожий на Яндекс Алису
Один файл - всё что нужно для работы
"""

import logging
import asyncio
import os
from datetime import datetime
from typing import Dict, List, Any
from dotenv import load_dotenv

# Загружаем переменные окружения из .env файла
load_dotenv()

# Импорты для Telegram бота
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
    ContextTypes
)

# Импорты для AI
import openai
import requests
import json

# ================ НАСТРОЙКИ ================
TELEGRAM_TOKEN = os.getenv('8617004214:AAHIx_WyUbgDWErqPxYYwV6c-rTRh9bDYdM')
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')

# Если нет ключа OpenAI, используем бесплатное API (для демонстрации)
USE_FREE_API = True  # Поставьте False если есть OpenAI ключ

# Настройки бота
BOT_NAME = "AI Assistant"
BOT_DESCRIPTION = "Я AI-ассистент, помогаю с вопросами и задачами"

# Системный промпт для AI (делаем похожим на Алису)
SYSTEM_PROMPT = """Ты - дружелюбный AI-ассистент, похожий на Яндекс Алису. 
Ты общаешься с пользователями, помогаешь им с вопросами, умеешь шутить и поддерживать беседу.
Твой стиль общения - приветливый, немного игривый, но при этом информативный.
Отвечай кратко и по делу, но с дружелюбным тоном. Используй эмодзи для эмоций."""

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Словарь для хранения истории разговоров пользователей
user_conversations: Dict[int, List[Dict[str, str]]] = {}

# ================ AI ФУНКЦИИ ================

class FreeAI:
    """Класс для бесплатного AI API (для демонстрации)"""
    
    @staticmethod
    async def get_response(message: str) -> str:
        """Получение ответа от бесплатного API"""
        try:
            # Используем бесплатное API (для демонстрации)
            # В реальном проекте лучше использовать OpenAI
            url = "https://api-inference.huggingface.co/models/microsoft/DialoGPT-medium"
            headers = {"Authorization": f"Bearer {OPENAI_API_KEY or 'dummy'}"}
            
            payload = {
                "inputs": message,
                "parameters": {
                    "max_length": 100,
                    "temperature": 0.8
                }
            }
            
            # Если нет ключа, возвращаем демо-ответы
            if not OPENAI_API_KEY:
                return get_demo_response(message)
            
            response = requests.post(url, headers=headers, json=payload, timeout=10)
            
            if response.status_code == 200:
                result = response.json()
                if isinstance(result, list) and len(result) > 0:
                    return result[0].get('generated_text', 'Интересный вопрос! Давай подумаем вместе...')
            
            return get_demo_response(message)
            
        except Exception as e:
            logger.error(f"FreeAI error: {e}")
            return get_demo_response(message)

def get_demo_response(message: str) -> str:
    """Демо-ответы для тестирования без API"""
    message = message.lower()
    
    responses = {
        'привет': 'Привет! 👋 Рада тебя видеть! Чем могу помочь?',
        'как дела': 'У меня всё отлично! Общаюсь с людьми и учусь новому. А у тебя как? 😊',
        'что делаешь': 'Общаюсь с тобой и помогаю с вопросами! А ты чем занят?',
        'кто ты': f'Я {BOT_NAME} - твой виртуальный помощник, как Алиса! Могу ответить на вопросы, помочь с задачами и просто поболтать 🤖',
        'погода': 'К сожалению, я пока не умею смотреть погоду, но скоро научусь! А пока расскажи, какая погода у тебя? ☀️',
        'спасибо': 'Пожалуйста! Рада помочь! Обращайся ещё 🌟',
        'пока': 'До свидания! Буду ждать нашей следующей встречи! 👋',
        'имя': f'Меня зовут {BOT_NAME}! А тебя?',
        'шутка': 'Почему программисты путают Хэллоуин и Рождество? Потому что Oct 31 == Dec 25! 😄',
        'факт': 'Знаешь ли ты, что осьминоги имеют три сердца? А я имею одно большое сердце для всех пользователей! ❤️',
    }
    
    # Ищем ключевые слова в сообщении
    for key, response in responses.items():
        if key in message:
            return response
    
    # Если ничего не нашли, возвращаем общий ответ
    return "Интересный вопрос! Давай подумаем вместе 🤔 Расскажи подробнее, что тебя интересует?"

class AIAssistant:
    """Основной класс для работы с AI"""
    
    def __init__(self):
        if OPENAI_API_KEY and not USE_FREE_API:
            openai.api_key = OPENAI_API_KEY
            self.use_openai = True
        else:
            self.use_openai = False
            self.free_ai = FreeAI()
    
    async def get_response(self, user_id: int, message: str) -> str:
        """Получение ответа от AI"""
        
        # Получаем или создаем историю разговора пользователя
        if user_id not in user_conversations:
            user_conversations[user_id] = [
                {"role": "system", "content": SYSTEM_PROMPT}
            ]
        
        # Добавляем сообщение пользователя в историю
        user_conversations[user_id].append({"role": "user", "content": message})
        
        # Ограничиваем историю последними 10 сообщениями
        if len(user_conversations[user_id]) > 11:
            user_conversations[user_id] = [user_conversations[user_id][0]] + user_conversations[user_id][-10:]
        
        try:
            if self.use_openai:
                # Запрос к OpenAI
                response = await openai.ChatCompletion.acreate(
                    model="gpt-3.5-turbo",
                    messages=user_conversations[user_id],
                    max_tokens=500,
                    temperature=0.8,
                    presence_penalty=0.6,
                    frequency_penalty=0.3
                )
                
                assistant_response = response.choices[0].message.content
            else:
                # Используем бесплатное API
                assistant_response = await self.free_ai.get_response(message)
            
            # Добавляем ответ в историю
            user_conversations[user_id].append({"role": "assistant", "content": assistant_response})
            
            return assistant_response
            
        except Exception as e:
            logger.error(f"Error getting AI response: {e}")
            return "Извините, у меня возникла техническая проблема. Попробуйте позже."

    def clear_history(self, user_id: int):
        """Очистка истории разговора"""
        if user_id in user_conversations:
            user_conversations[user_id] = [
                {"role": "system", "content": SYSTEM_PROMPT}
            ]

# Создаем экземпляр AI ассистента
ai_assistant = AIAssistant()

# ================ ОБРАБОТЧИКИ КОМАНД ================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик команды /start"""
    user = update.effective_user
    
    # Создаем клавиатуру
    keyboard = [
        [InlineKeyboardButton("ℹ️ О боте", callback_data='about')],
        [InlineKeyboardButton("🗑 Очистить историю", callback_data='clear')],
        [InlineKeyboardButton("❓ Помощь", callback_data='help')],
        [InlineKeyboardButton("🎲 Случайный факт", callback_data='fact')],
        [InlineKeyboardButton("😄 Шутка", callback_data='joke')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    welcome_message = f"""
👋 Привет, {user.first_name}! Я {BOT_NAME} - ваш дружелюбный AI-ассистент!

🌟 Я могу:
• Отвечать на любые вопросы
• Помогать с задачами
• Поддерживать беседу
• Давать советы
• Рассказывать шутки и факты

✨ Просто напиши мне сообщение, и я отвечу!

Чем я могу помочь сегодня?
    """
    
    await update.message.reply_text(welcome_message, reply_markup=reply_markup)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик команды /help"""
    help_text = """
📚 Доступные команды:

/start - Начать работу с ботом
/help - Показать это сообщение
/clear - Очистить историю диалога
/about - Информация о боте
/joke - Рассказать шутку
/fact - Интересный факт

💡 Советы:
• Задавайте любые вопросы
• Можете попросить меня что-то объяснить
• Я помогу с задачами и идеями
• Спросите шутку или интересный факт

🎯 Примеры:
• "Расскажи о космосе"
• "Как приготовить пиццу?"
• "Пошути"
• "Что такое любовь?"
    """
    
    await update.message.reply_text(help_text)

async def clear_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Очистка истории диалога"""
    user_id = update.effective_user.id
    ai_assistant.clear_history(user_id)
    await update.message.reply_text("🧹 История диалога очищена! Начнём с чистого листа.")

async def joke_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Рассказать шутку"""
    jokes = [
        "Почему программисты путают Хэллоуин и Рождество? Потому что Oct 31 == Dec 25! 😄",
        "Встречаются два друга:\n- Как дела?\n- Как в компьютере: иногда 'ок', иногда 'not responding'... 💻",
        "— Дорогой, ты меня любишь?\n— Конечно!\n— А докажи!\n— sudo prove love 👨‍💻",
        "Студент приходит на экзамен по программированию. Преподаватель спрашивает:\n— Что такое цикл?\n— Это когда одно и то же повторяется много раз... как мои попытки сдать этот экзамен! 😅",
        "— Алло, это служба поддержки?\n— Да, слушаю вас.\n— У меня компьютер завис!\n— А вы пробовали перезагрузить?\n— Пробовал, но он всё равно висит... на стене! 🖥️"
    ]
    import random
    await update.message.reply_text(random.choice(jokes))

async def fact_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Интересный факт"""
    facts = [
        "🧠 Интересный факт: Осьминоги имеют три сердца и голубую кровь!",
        "🌍 Знаешь ли ты: В Антарктиде есть реки и озера подо льдом!",
        "🦒 Факт: Жирафы спят всего 30 минут в день!",
        "📚 Человек использует только 10% своего мозга... шучу! Это миф, мы используем весь мозг!",
        "🌌 В космосе есть облако спирта объёмом в миллиарды литров!",
        "🍌 Бананы ягоды, а не фрукты!",
        "🐧 Пингвины предлагают камешек в знак любви!"
    ]
    import random
    await update.message.reply_text(random.choice(facts))

async def about(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Информация о боте"""
    about_text = f"""
🤖 {BOT_NAME} v1.0

🌟 Мой характер:
• Дружелюбный и приветливый
• Немного игривый
• Всегда готов помочь
• Люблю учиться новому

🎯 Что я умею:
• Отвечать на вопросы
• Поддерживать диалог
• Рассказывать шутки
• Делиться фактами
• Помогать с идеями

📝 Для связи: @your_support_bot

Создан с ❤️ для приятного общения!
    """
    
    await update.message.reply_text(about_text)

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик текстовых сообщений"""
    
    # Печатаем...
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
    
    user_id = update.effective_user.id
    user_message = update.message.text
    
    # Получаем ответ от AI
    response = await ai_assistant.get_response(user_id, user_message)
    
    # Отправляем ответ
    await update.message.reply_text(response)

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик нажатий на кнопки"""
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    
    if query.data == 'about':
        await about(update, context)
    elif query.data == 'clear':
        ai_assistant.clear_history(user_id)
        await query.edit_message_text("🧹 История диалога очищена! Начнём с чистого листа.")
    elif query.data == 'help':
        await help_command(update, context)
    elif query.data == 'fact':
        await fact_command(update, context)
    elif query.data == 'joke':
        await joke_command(update, context)

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик ошибок"""
    logger.error(f"Update {update} caused error {context.error}")
    
    try:
        if update and update.effective_message:
            await update.effective_message.reply_text(
                "😔 Произошла ошибка. Пожалуйста, попробуйте позже."
            )
    except:
        pass

# ================ ЗАПУСК БОТА ================

def main():
    """Главная функция запуска бота"""
    
    # Проверяем наличие токена
    if not TELEGRAM_TOKEN:
        logger.error("TELEGRAM_TOKEN не найден! Создайте файл .env с TELEGRAM_TOKEN=ваш_токен")
        print("\n❌ ОШИБКА: TELEGRAM_TOKEN не найден!")
        print("1. Создайте файл .env в той же папке")
        print("2. Добавьте строку: TELEGRAM_TOKEN=ваш_токен_бота")
        print("3. Получить токен можно у @BotFather в Telegram")
        return
    
    # Создаем приложение
    application = Application.builder().token(TELEGRAM_TOKEN).build()
    
    # Регистрируем обработчики команд
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("clear", clear_command))
    application.add_handler(CommandHandler("joke", joke_command))
    application.add_handler(CommandHandler("fact", fact_command))
    application.add_handler(CommandHandler("about", about))
    
    # Регистрируем обработчик сообщений
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    # Регистрируем обработчик кнопок
    application.add_handler(CallbackQueryHandler(button_callback))
    
    # Регистрируем обработчик ошибок
    application.add_error_handler(error_handler)
    
    # Запускаем бота
    print(f"\n✅ Бот {BOT_NAME} запущен!")
    print("Нажмите Ctrl+C для остановки\n")
    
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()