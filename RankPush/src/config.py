"""
Конфігурація бота Розклад УКД
"""
import os
from dotenv import load_dotenv

load_dotenv()

# Telegram Bot
BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN не встановлено в .env")

# Режим розробки: авто-підтвердження, вибір ролі
DEV_MODE = os.getenv("DEV_MODE", "false").lower() in ("true", "1", "yes")

# ID розробника для авто-налаштування
DEV_USER_ID = os.getenv("DEV_USER_ID")
if DEV_USER_ID:
    try:
        DEV_USER_ID = int(DEV_USER_ID)
    except ValueError:
        DEV_USER_ID = None

# Шляхи
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "rankpush.db")

# Пороги відвідуваності (у відсотках)
ATTENDANCE_WARNING_YELLOW = 20  # жовте попередження
ATTENDANCE_WARNING_RED = 30     # червоне + сповіщення куратору
ATTENDANCE_CRITICAL = 40        # критично

# Пороги успішності для звітів
GRADE_WARNING_AFTER_M1 = 40  # мінімум після першого модуля
GRADE_WARNING_AFTER_M2 = 55  # мінімум після другого модуля

# Максимальні бали
MAX_KR = 20      # контрольна робота
MAX_MODULE = 30  # модуль
MAX_PASS_MID = 40   # залік проміжна
MAX_PASS_FINAL = 60 # залік підсумкова

# Час автоматичних сповіщень
SCHEDULE_REMINDER_HOUR = 7
SCHEDULE_REMINDER_MINUTE = 30
WEEKLY_REPORT_DAY = "fri"
WEEKLY_REPORT_HOUR = 18
WEEKLY_REPORT_MINUTE = 0
