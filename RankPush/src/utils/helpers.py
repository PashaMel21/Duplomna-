"""
Допоміжні функції
"""
from datetime import date, timedelta


def format_date(d: date) -> str:
    """Форматувати дату у вигляді ДД.ММ.РРРР"""
    return d.strftime("%d.%m.%Y")


def format_date_short(d: date) -> str:
    """Форматувати дату у вигляді ДД.ММ"""
    return d.strftime("%d.%m")


def get_week_dates(start_date: date = None) -> tuple[date, date]:
    """Отримати дати початку та кінця поточного тижня"""
    if start_date is None:
        start_date = date.today()

    # Понеділок поточного тижня
    monday = start_date - timedelta(days=start_date.weekday())
    # Неділя поточного тижня
    sunday = monday + timedelta(days=6)

    return monday, sunday


def pluralize(n: int, forms: tuple[str, str, str]) -> str:
    """
    Відмінювання слів залежно від числа.
    forms = (один, два-чотири, багато)
    Наприклад: pluralize(5, ("день", "дні", "днів")) -> "днів"
    """
    if n % 10 == 1 and n % 100 != 11:
        return forms[0]
    elif 2 <= n % 10 <= 4 and (n % 100 < 10 or n % 100 >= 20):
        return forms[1]
    else:
        return forms[2]


def days_until(target_date: date) -> int:
    """Кількість днів до дати"""
    return (target_date - date.today()).days


def format_days_left(target_date: date) -> str:
    """Форматувати кількість днів до дати"""
    days = days_until(target_date)

    if days < 0:
        return "минуло"
    elif days == 0:
        return "сьогодні"
    elif days == 1:
        return "завтра"
    else:
        word = pluralize(days, ("день", "дні", "днів"))
        return f"через {days} {word}"


def truncate_text(text: str, max_length: int = 100, suffix: str = "...") -> str:
    """Обрізати текст до максимальної довжини"""
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix


def escape_markdown(text: str) -> str:
    """Екранувати спеціальні символи Markdown"""
    special_chars = ['_', '*', '[', ']', '(', ')', '~', '`', '>', '#', '+', '-', '=', '|', '{', '}', '.', '!']
    for char in special_chars:
        text = text.replace(char, f'\\{char}')
    return text
