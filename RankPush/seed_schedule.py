"""
Скрипт для внесення розкладу групи ІПЗд-22-1
на основi даних з сайту розкладу
"""
import asyncio
import sys

# Фiкс кодування для Windows
if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

sys.path.insert(0, '.')

from src.database.connection import init_db, get_db, close_db
from src.database.queries import (
    get_group_by_name, create_subject, get_subjects_by_group,
    add_schedule_item, clear_schedule
)
from src.database.models import SubjectType, WeekType


# Предмети з розкладу
SUBJECTS_LIST = [
    ("Розробка комерційних продуктів", SubjectType.RATED),
    ("Introduction to Machine Learning for Data Science", SubjectType.RATED),
    ("Методологія наукових досліджень", SubjectType.RATED),
    ("Моделювання персонажу", SubjectType.RATED),
    ("Скріптинні середовища", SubjectType.RATED),
    ("Комп'ютерна графіка", SubjectType.RATED),
    ("Біржовар", SubjectType.RATED),
    ("Нейронні мережі", SubjectType.RATED),
    ("Комп'ютерна підтримка", SubjectType.RATED),
    ("Поведінковий маркетинг", SubjectType.RATED),
    ("Мультимедійний контент", SubjectType.RATED),
]

# Розклад на тиждень (день: [(пара, предмет, аудиторія), ...])
SCHEDULE = {
    # Понеділок
    0: [
        (3, "Розробка комерційних продуктів", "дист."),
        (4, "Introduction to Machine Learning for Data Science", "дист."),
        (5, "Методологія наукових досліджень", "дист."),
        (6, "Моделювання персонажу", "дист."),
        (7, "Скріптинні середовища", "дист."),
    ],
    # Вівторок
    1: [
        (1, "Комп'ютерна графіка", "дист."),
        (2, "Introduction to Machine Learning for Data Science", "дист."),
        (3, "Біржовар", "дист."),
        (4, "Нейронні мережі", "дист."),
        (5, "Моделювання персонажу", "дист."),
        (6, "Скріптинні середовища", "дист."),
    ],
    # Середа
    2: [
        (1, "Introduction to Machine Learning for Data Science", "дист."),
        (2, "Комп'ютерна графіка", "дист."),
        (3, "Комп'ютерна графіка", "дист."),
        (5, "Нейронні мережі", "дист."),
    ],
    # Четвер
    3: [
        (1, "Комп'ютерна графіка", "дист."),
        (2, "Introduction to Machine Learning for Data Science", "дист."),
        (3, "Комп'ютерна підтримка", "дист."),
        (4, "Нейронні мережі", "дист."),
        (5, "Моделювання персонажу", "дист."),
        (6, "Поведінковий маркетинг", "дист."),
        (7, "Поведінковий маркетинг", "дист."),
    ],
    # П'ятниця
    4: [
        (1, "Комп'ютерна графіка", "дист."),
        (2, "Розробка комерційних продуктів", "дист."),
        (3, "Поведінковий маркетинг", "дист."),
        (4, "Поведінковий маркетинг", "дист."),
        (5, "Мультимедійний контент", "дист."),
        (6, "Моделювання персонажу", "дист."),
    ],
}


async def seed_schedule():
    """Внести розклад"""
    print("=" * 60)
    print("Rozklad UKD - Vnesennia rozkladu")
    print("=" * 60)

    await init_db()
    db = await get_db()

    # Знаходимо групу з ID 2 (основна група)
    cursor = await db.execute("SELECT id, name FROM groups WHERE id = 2")
    row = await cursor.fetchone()
    if row:
        group_id = row["id"]
        print(f"[OK] Grupa znaidena (ID: {group_id})")
    else:
        print("[ERROR] Grupa ne znaidena!")
        return

    # Очищаємо старий розклад
    await db.execute("DELETE FROM schedule_template WHERE group_id = ?", (group_id,))
    await db.commit()
    print("[OK] Staryi rozklad ochyshcheno")

    # Видаляємо старі предмети
    await db.execute("DELETE FROM subjects WHERE group_id = ?", (group_id,))
    await db.commit()
    print("[OK] Stari predmety vydaleno")

    # Створюємо предмети
    print("\nStvorennia predmetiv...")
    subject_ids = {}
    for name, stype in SUBJECTS_LIST:
        await create_subject(group_id, name, stype)
        print(f"   [+] {name}")

    # Отримуємо ID предметiв
    subjects = await get_subjects_by_group(group_id)
    for s in subjects:
        subject_ids[s.name] = s.id

    # Вносимо розклад
    print("\nVnesennia rozkladu...")
    days_names = ["Ponedilok", "Vivtorok", "Sereda", "Chetver", "Piatnytsia"]

    for day, lessons in SCHEDULE.items():
        day_name = days_names[day]
        for lesson_num, subject_name, classroom in lessons:
            if subject_name in subject_ids:
                await add_schedule_item(
                    group_id=group_id,
                    week_type=WeekType.NUMERATOR,
                    day_of_week=day,
                    lesson_number=lesson_num,
                    subject_id=subject_ids[subject_name],
                    classroom=classroom
                )
        print(f"   [+] {day_name}: {len(lessons)} par")

    await close_db()

    print("\n" + "=" * 60)
    print("✅ Розклад успішно внесено!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(seed_schedule())
