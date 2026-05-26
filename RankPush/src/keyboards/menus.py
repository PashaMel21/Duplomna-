"""
Reply клавіатури (головні меню)
"""
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from src.database.models import Role


def get_main_menu(role: Role) -> ReplyKeyboardMarkup:
    """Отримати головне меню залежно від ролі"""
    if role == Role.CURATOR:
        return get_curator_menu()
    else:
        return get_student_menu()


def get_student_menu() -> ReplyKeyboardMarkup:
    """Меню студента"""
    keyboard = [
        [KeyboardButton(text="📅 Розклад"), KeyboardButton(text="📊 Мої оцінки")],
        [KeyboardButton(text="📋 Мої пропуски")],
        [KeyboardButton(text="✉️ Написати куратору"), KeyboardButton(text="📨 Вхідні")],
    ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)




def get_curator_menu() -> ReplyKeyboardMarkup:
    """Меню куратора"""
    keyboard = [
        [KeyboardButton(text="📊 Журнал групи"), KeyboardButton(text="📅 Розклад")],
        [KeyboardButton(text="✏️ Оцінки"), KeyboardButton(text="📋 Відвідуваність")],
        [KeyboardButton(text="📈 Звіт"), KeyboardButton(text="📥 Експорт журналу")],
        [KeyboardButton(text="👥 Студенти"), KeyboardButton(text="📚 Предмети")],
        [KeyboardButton(text="📢 Розсилка"), KeyboardButton(text="✉️ Написати студенту")],
        [KeyboardButton(text="✅ Заявки"), KeyboardButton(text="📨 Вхідні")],
        [KeyboardButton(text="⚙️ Налаштування")],
    ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)


def get_cancel_keyboard() -> ReplyKeyboardMarkup:
    """Клавіатура з кнопкою скасування"""
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ Скасувати")]],
        resize_keyboard=True
    )


def get_confirm_keyboard() -> ReplyKeyboardMarkup:
    """Клавіатура підтвердження"""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="✅ Підтвердити"), KeyboardButton(text="❌ Скасувати")]
        ],
        resize_keyboard=True
    )


def get_yes_no_keyboard() -> ReplyKeyboardMarkup:
    """Клавіатура Так/Ні"""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="✅ Так"), KeyboardButton(text="❌ Ні")]
        ],
        resize_keyboard=True
    )


def get_schedule_menu() -> ReplyKeyboardMarkup:
    """Меню перегляду розкладу"""
    keyboard = [
        [KeyboardButton(text="📅 На сьогодні"), KeyboardButton(text="📅 На завтра")],
        [KeyboardButton(text="📅 На тиждень")],
        [KeyboardButton(text="🔙 Назад")],
    ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)


def get_days_keyboard() -> ReplyKeyboardMarkup:
    """Клавіатура вибору дня тижня"""
    keyboard = [
        [KeyboardButton(text="Понеділок"), KeyboardButton(text="Вівторок")],
        [KeyboardButton(text="Середа"), KeyboardButton(text="Четвер")],
        [KeyboardButton(text="П'ятниця"), KeyboardButton(text="Субота")],
        [KeyboardButton(text="✅ Завершити день"), KeyboardButton(text="❌ Скасувати")],
    ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)


def get_week_type_keyboard() -> ReplyKeyboardMarkup:
    """Клавіатура вибору типу тижня"""
    keyboard = [
        [KeyboardButton(text="Чисельник"), KeyboardButton(text="Знаменник")],
        [KeyboardButton(text="❌ Скасувати")],
    ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)


def remove_keyboard() -> ReplyKeyboardRemove:
    """Прибрати клавіатуру"""
    return ReplyKeyboardRemove()
