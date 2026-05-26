"""
Планувальник автоматичних задач (APScheduler)
"""
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from aiogram import Bot

from src.config import (
    SCHEDULE_REMINDER_HOUR, SCHEDULE_REMINDER_MINUTE,
    WEEKLY_REPORT_DAY, WEEKLY_REPORT_HOUR, WEEKLY_REPORT_MINUTE
)
from src.services.notifications import NotificationService


scheduler = AsyncIOScheduler()


async def send_daily_schedules(bot: Bot):
    """Надіслати щоденний розклад всім групам"""
    from src.database.connection import get_db

    db = await get_db()
    cursor = await db.execute("SELECT id FROM groups")
    groups = await cursor.fetchall()

    notifier = NotificationService(bot)

    for group in groups:
        try:
            await notifier.send_daily_schedule(group["id"])
        except Exception as e:
            print(f"Помилка надсилання розкладу для групи {group['id']}: {e}")


async def send_deadline_reminders(bot: Bot, days_before: int):
    """Надіслати нагадування про дедлайни"""
    from src.database.connection import get_db

    db = await get_db()
    cursor = await db.execute("SELECT id FROM groups")
    groups = await cursor.fetchall()

    notifier = NotificationService(bot)

    for group in groups:
        try:
            await notifier.send_deadline_reminders(group["id"], days_before)
        except Exception as e:
            print(f"Помилка надсилання нагадувань для групи {group['id']}: {e}")


async def send_weekly_reports(bot: Bot):
    """Надіслати тижневі звіти кураторам"""
    from src.database.connection import get_db

    db = await get_db()
    cursor = await db.execute("SELECT id FROM groups WHERE curator_id IS NOT NULL")
    groups = await cursor.fetchall()

    notifier = NotificationService(bot)

    for group in groups:
        try:
            await notifier.send_weekly_report(group["id"])
        except Exception as e:
            print(f"Помилка надсилання звіту для групи {group['id']}: {e}")


def setup_scheduler(bot: Bot):
    """Налаштувати планувальник"""

    # Щоденний розклад о 7:30
    scheduler.add_job(
        send_daily_schedules,
        CronTrigger(
            hour=SCHEDULE_REMINDER_HOUR,
            minute=SCHEDULE_REMINDER_MINUTE
        ),
        args=[bot],
        id="daily_schedule",
        replace_existing=True
    )

    # Нагадування за 3 дні до дедлайну о 10:00
    scheduler.add_job(
        send_deadline_reminders,
        CronTrigger(hour=10, minute=0),
        args=[bot, 3],
        id="deadline_3days",
        replace_existing=True
    )

    # Нагадування за 1 день до дедлайну о 10:00
    scheduler.add_job(
        send_deadline_reminders,
        CronTrigger(hour=10, minute=0),
        args=[bot, 1],
        id="deadline_1day",
        replace_existing=True
    )

    # Тижневий звіт у п'ятницю о 18:00
    scheduler.add_job(
        send_weekly_reports,
        CronTrigger(
            day_of_week=WEEKLY_REPORT_DAY,
            hour=WEEKLY_REPORT_HOUR,
            minute=WEEKLY_REPORT_MINUTE
        ),
        args=[bot],
        id="weekly_report",
        replace_existing=True
    )

    scheduler.start()
    print("[OK] Планувальник запущено")


def stop_scheduler():
    """Зупинити планувальник"""
    if scheduler.running:
        scheduler.shutdown()
        print("[STOP] Планувальник зупинено")
