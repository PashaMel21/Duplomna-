"""
Розклад УКД — Telegram-бот для контролю успішності студентів
Точка входу
"""
import asyncio
import logging
import sys

# Фікс кодування для Windows консолі
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from src.config import BOT_TOKEN
from src.database.connection import init_db, close_db
from src.handlers import get_all_routers
from src.scheduler import setup_scheduler
from src.scheduler.jobs import stop_scheduler


# Налаштування логування
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


async def on_startup(bot: Bot):
    """Виконується при запуску бота"""
    logger.info("🚀 Ініціалізація бота...")

    # Ініціалізація БД
    await init_db()
    logger.info("✅ База даних ініціалізована")

    # Запуск планувальника
    setup_scheduler(bot)

    logger.info("✅ Бот готовий до роботи!")


async def on_shutdown(bot: Bot):
    """Виконується при зупинці бота"""
    logger.info("⏹ Зупинка бота...")

    # Зупинка планувальника
    stop_scheduler()

    # Закриття БД
    await close_db()

    logger.info("👋 Бот зупинено")


async def main():
    """Головна функція"""
    # Створення бота
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )

    # Створення диспетчера
    dp = Dispatcher(storage=MemoryStorage())

    # Реєстрація роутерів
    for router in get_all_routers():
        dp.include_router(router)

    # Реєстрація хуків
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    # Запуск бота
    logger.info("🤖 Запуск Розклад УКД...")

    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("👋 Бот зупинено користувачем")
