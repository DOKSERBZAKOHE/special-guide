"""
Telegram AI Bot - Ассистент похожий на Яндекс Алису
Исправленная версия для Render.com
"""

import logging
import os
from typing import Dict, List
from dotenv import load_dotenv

# Загружаем переменные окружения из .env файла если он есть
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
import random

# ================ НАСТРОЙКИ ================
# Берем переменные из окружения (Render) или из .env файла
TELEGRAM_TOKEN = os.environ.get('TELEGRAM_TOKEN') or os.getenv('TELEGRAM_TOKEN')
OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY') or os.getenv('OPENAI_API_KEY')

# Проверяем наличие токена
if not TELEGRAM_TOKEN:
    print("❌ ОШИБКА: TELEGRAM_TOKEN не найден!")
    print("Убедитесь что переменная TELEGRAM_TOKEN добавлена в Environment Variables на Render")
    print("Или создайте файл .env с TELEGRAM_TOKEN=ваш_токен")
    exit(1)

# Настройки бота
BOT_NAME = "AI Assistant"
USE_FREE_API = True  # Поставьте False если есть OpenAI ключ

# Системный промпт для AI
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
    
    for key, response in responses.items():
        if key in message:
            return response
    
    return "Интересный вопрос! Давай подумаем вместе 🤔 Расскажи подробнее, что тебя интересует?"

class AIAssistant:
    """Основной класс для работы с AI"""
    
    def __init__(self):
        if OPENAI_API_KEY and not USE_FREE_API:
            openai.api_key = OPENAI_API_KEY
            self.use_openai = True
        else:
            self.use_openai = False
    
    async def get_response(self, user_id: int, message: str) -> str:
        """Получение ответа от AI"""
        
        if user_id not in user_conversations:
            user_conversations[user_id] = [
                {"role": "system", "content": SYSTEM_PROMPT}
            ]
        
        user_conversations[user_id].append({"role": "user", "content": message})
        
        if len(user_conversations[user_id]) > 11:
            user_conversations[user_id] = [user_conversations[user_id][0]] + user_conversations[user_id][-10:]
        
        try:
            if self.use_openai:
                response = await openai.ChatCompletion.acreate(
                    model="gpt-3.5-turbo",
                    messages=user_conversations[user_id],
                    max_tokens=500,
                    temperature=0.8
                )
                assistant_response = response.choices[0].message.content
            else:
                assistant_response = get_demo_response(message)
            
            user_conversations[user_id].append({"role": "assistant", "content": assistant_response})
            return assistant_response
            
        except Exception as e:
            logger.error(f"Error: {e}")
            return "Извините, техническая проблема. Попробуйте позже."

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
• Поддерживать беседу
• Рассказывать шутки и факты

✨ Просто напиши мне сообщение!

Чем я могу помочь сегодня?
    """
    
    await update.message.reply_text(welcome_message, reply_markup=reply_markup)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик команды /help"""
    help_text = """
📚 Доступные команды:

/start - Начать работу
/help - Показать это сообщение
/clear - Очистить историю
/about - Информация о боте
/joke - Рассказать шутку
/fact - Интересный факт

💡 Просто напиши сообщение - я отвечу!
    """
    await update.message.reply_text(help_text)

async def clear_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Очистка истории"""
    user_id = update.effective_user.id
    ai_assistant.clear_history(user_id)
    await update.message.reply_text("🧹 История диалога очищена!")

async def joke_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Шутка"""
    jokes = [
        "Почему программисты путают Хэллоуин и Рождество? Oct 31 == Dec 25! 😄",
        "Встречаются два друга:\n- Как дела?\n- Как в компьютере: то 'ок', то 'not responding'... 💻",
        "— Дорогой, ты меня любишь?\n— Конечно!\n— А докажи!\n— sudo prove love 👨‍💻",
    ]
    await update.message.reply_text(random.choice(jokes))

async def fact_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Факт"""
    facts = [
        "🧠 Осьминоги имеют три сердца и голубую кровь!",
        "🌍 В Антарктиде есть реки и озера подо льдом!",
        "🦒 Жирафы спят всего 30 минут в день!",
        "🍌 Бананы - это ягоды, а не фрукты!",
    ]
    await update.message.reply_text(random.choice(facts))

async def about(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """О боте"""
    about_text = f"""
🤖 {BOT_NAME} v1.0

🌟 Дружелюбный AI-ассистент
• Отвечаю на вопросы
• Поддерживаю диалог
• Рассказываю шутки

Создан с ❤️
    """
    await update.message.reply_text(about_text)

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик сообщений"""
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
    
    user_id = update.effective_user.id
    user_message = update.message.text
    
    response = await ai_assistant.get_response(user_id, user_message)
    await update.message.reply_text(response)

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик кнопок"""
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    
    if query.data == 'about':
        await about(update, context)
    elif query.data == 'clear':
        ai_assistant.clear_history(user_id)
        await query.edit_message_text("🧹 История очищена!")
    elif query.data == 'help':
        await help_command(update, context)
    elif query.data == 'fact':
        await fact_command(update, context)
    elif query.data == 'joke':
        await joke_command(update, context)

# ================ ЗАПУСК БОТА ================

def main():
    """Запуск бота"""
    
    # Создаем приложение
    application = Application.builder().token(TELEGRAM_TOKEN).build()
    
    # Регистрируем обработчики
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("clear", clear_command))
    application.add_handler(CommandHandler("joke", joke_command))
    application.add_handler(CommandHandler("fact", fact_command))
    application.add_handler(CommandHandler("about", about))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.add_handler(CallbackQueryHandler(button_callback))
    
    # Запускаем
    print(f"\n✅ Бот {BOT_NAME} запущен!")
    print("Нажмите Ctrl+C для остановки\n")
    
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()
