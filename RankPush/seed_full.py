"""
Повний сідер для групи ІПЗд-22-1
Створює: групу, куратора, 10 студентів, предмети, розклад, оцінки, пропуски
"""
import asyncio
import random
import sys
from datetime import date, timedelta, datetime

if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except:
        pass

sys.path.insert(0, '.')

from src.database.connection import init_db, get_db, close_db
from src.database.models import SubjectType, WeekType, GradeType

# ========== КОНФIГУРАЦIЯ ==========

# Telegram ID куратора (замiни на свiй)
CURATOR_ID = 8116147936
CURATOR_NAME = "Куратор ІПЗд-22-1"

# Група
GROUP_NAME = "ІПЗд-22-1"
SEMESTER_START = date(2026, 2, 2)

# 10 студентiв з рiзними рiвнями успiшностi
STUDENTS = [
    (100000001, "Андрієнко Олександр", "excellent"),   # вiдмiнник
    (100000002, "Бойко Марія", "excellent"),           # вiдмiнниця
    (100000003, "Василенко Дмитро", "good"),           # хорошист
    (100000004, "Гончаренко Анна", "good"),            # хорошистка
    (100000005, "Дорошенко Максим", "average"),        # середняк
    (100000006, "Ємельяненко Юлія", "average"),        # середнячка
    (100000007, "Захарченко Артем", "average"),        # середняк
    (100000008, "Іваненко Катерина", "poor"),          # слабка
    (100000009, "Коваленко Богдан", "poor"),           # слабкий
    (100000010, "Лисенко Софія", "skipper"),           # прогульниця
]

# Предмети
SUBJECTS = [
    ("Розробка комерційних продуктів", SubjectType.RATED),
    ("Introduction to Machine Learning", SubjectType.RATED),
    ("Методологія наукових досліджень", SubjectType.RATED),
    ("Моделювання персонажу", SubjectType.RATED),
    ("Скріптинні середовища", SubjectType.RATED),
    ("Комп'ютерна графіка", SubjectType.RATED),
]

# Розклад
SCHEDULE = {
    0: [(3, "Розробка комерційних продуктів", "дист."),
        (4, "Introduction to Machine Learning", "дист."),
        (5, "Методологія наукових досліджень", "дист."),
        (6, "Моделювання персонажу", "дист."),
        (7, "Скріптинні середовища", "дист.")],
    1: [(1, "Комп'ютерна графіка", "дист."),
        (2, "Introduction to Machine Learning", "дист."),
        (4, "Моделювання персонажу", "дист."),
        (5, "Скріптинні середовища", "дист.")],
    2: [(1, "Introduction to Machine Learning", "дист."),
        (2, "Комп'ютерна графіка", "дист."),
        (3, "Комп'ютерна графіка", "дист.")],
    3: [(1, "Комп'ютерна графіка", "дист."),
        (2, "Introduction to Machine Learning", "дист."),
        (3, "Методологія наукових досліджень", "дист."),
        (5, "Моделювання персонажу", "дист.")],
    4: [(1, "Комп'ютерна графіка", "дист."),
        (2, "Розробка комерційних продуктів", "дист."),
        (5, "Скріптинні середовища", "дист."),
        (6, "Моделювання персонажу", "дист.")],
}


def generate_grade(level: str, max_score: int) -> int:
    """Генерує оцiнку залежно вiд рiвня студента"""
    ranges = {
        "excellent": (0.85, 1.0),
        "good": (0.70, 0.90),
        "average": (0.55, 0.75),
        "poor": (0.35, 0.60),
        "skipper": (0.20, 0.50),
    }
    low, high = ranges.get(level, (0.5, 0.7))
    return random.randint(int(max_score * low), int(max_score * high))


def should_attend(level: str) -> bool:
    """Чи буде студент присутнiй"""
    probs = {
        "excellent": 0.95,
        "good": 0.88,
        "average": 0.78,
        "poor": 0.65,
        "skipper": 0.45,
    }
    return random.random() < probs.get(level, 0.7)


async def seed():
    print("=" * 60)
    print("SEED: Stvorennia povnoi bazy dlia IPZd-22-1")
    print("=" * 60)

    await init_db()
    db = await get_db()

    # 1. Очищаємо стару базу
    print("\n[1] Ochyshchennia bazy...")
    await db.execute("DELETE FROM attendance")
    await db.execute("DELETE FROM grades")
    await db.execute("DELETE FROM conducted_lessons")
    await db.execute("DELETE FROM schedule_template")
    await db.execute("DELETE FROM messages")
    await db.execute("DELETE FROM subjects")
    await db.execute("DELETE FROM users")
    await db.execute("DELETE FROM groups")
    await db.commit()
    print("    OK")

    # 2. Створюємо групу
    print("\n[2] Stvorennia grupy...")
    await db.execute(
        """INSERT INTO groups (name, curator_id, week_parity_at_start, semester_start_date)
           VALUES (?, ?, ?, ?)""",
        (GROUP_NAME, CURATOR_ID, "numerator", SEMESTER_START.isoformat())
    )
    await db.commit()
    cursor = await db.execute("SELECT id FROM groups WHERE name = ?", (GROUP_NAME,))
    row = await cursor.fetchone()
    group_id = row["id"]
    print(f"    Grupa: {GROUP_NAME} (ID: {group_id})")

    # 3. Створюємо куратора
    print("\n[3] Stvorennia kuratora...")
    await db.execute(
        """INSERT INTO users (telegram_id, full_name, group_id, role, is_confirmed, is_expelled)
           VALUES (?, ?, ?, 'curator', 1, 0)""",
        (CURATOR_ID, CURATOR_NAME, group_id)
    )
    await db.commit()
    print(f"    Kurator: {CURATOR_NAME} (ID: {CURATOR_ID})")

    # 4. Створюємо студентiв
    print("\n[4] Stvorennia studentiv...")
    student_levels = {}
    for tg_id, name, level in STUDENTS:
        await db.execute(
            """INSERT INTO users (telegram_id, full_name, group_id, role, is_confirmed, is_expelled)
               VALUES (?, ?, ?, 'student', 1, 0)""",
            (tg_id, name, group_id)
        )
        student_levels[tg_id] = level
        print(f"    {name} ({level})")
    await db.commit()

    # 5. Створюємо предмети
    print("\n[5] Stvorennia predmetiv...")
    subject_ids = {}
    for subj_name, subj_type in SUBJECTS:
        # Розрахунок дат
        kr1 = SEMESTER_START + timedelta(weeks=4)
        m1 = SEMESTER_START + timedelta(weeks=8)
        kr2 = SEMESTER_START + timedelta(weeks=12)
        m2 = SEMESTER_START + timedelta(weeks=16)

        await db.execute(
            """INSERT INTO subjects (group_id, name, type, kr1_date, m1_date, kr2_date, m2_date)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (group_id, subj_name, subj_type.value, kr1.isoformat(), m1.isoformat(), kr2.isoformat(), m2.isoformat())
        )
        cursor = await db.execute("SELECT id FROM subjects WHERE name = ? AND group_id = ?", (subj_name, group_id))
        row = await cursor.fetchone()
        subject_ids[subj_name] = row["id"]
        print(f"    {subj_name}")
    await db.commit()

    # 6. Створюємо розклад
    print("\n[6] Stvorennia rozkladu...")
    days = ["Pn", "Vt", "Sr", "Cht", "Pt"]
    for day, lessons in SCHEDULE.items():
        for lesson_num, subj_name, classroom in lessons:
            if subj_name in subject_ids:
                await db.execute(
                    """INSERT INTO schedule_template
                       (group_id, week_type, day_of_week, lesson_number, subject_id, classroom)
                       VALUES (?, 'numerator', ?, ?, ?, ?)""",
                    (group_id, day, lesson_num, subject_ids[subj_name], classroom)
                )
        print(f"    {days[day]}: {len(lessons)} par")
    await db.commit()

    # 7. Генеруємо оцiнки (КР1 та М1 — минулi)
    print("\n[7] Generatsiia otsinok...")
    grades_count = 0
    for tg_id, name, level in STUDENTS:
        for subj_name, subj_type in SUBJECTS:
            subj_id = subject_ids[subj_name]
            # КР1 (max 20)
            kr1_score = generate_grade(level, 20)
            await db.execute(
                """INSERT INTO grades (student_id, subject_id, grade_type, score, recorded_by, recorded_at)
                   VALUES (?, ?, 'kr1', ?, ?, ?)""",
                (tg_id, subj_id, kr1_score, CURATOR_ID, datetime.now().isoformat())
            )
            # М1 (max 30)
            m1_score = generate_grade(level, 30)
            await db.execute(
                """INSERT INTO grades (student_id, subject_id, grade_type, score, recorded_by, recorded_at)
                   VALUES (?, ?, 'm1', ?, ?, ?)""",
                (tg_id, subj_id, m1_score, CURATOR_ID, datetime.now().isoformat())
            )
            grades_count += 2
    await db.commit()
    print(f"    Vneseno {grades_count} otsinok")

    # 8. Генеруємо пропуски (за останнi 4 тижнi)
    print("\n[8] Generatsiia propuskiv...")
    today = date.today()
    absences_count = 0
    conducted_count = 0

    # Генеруємо 4 тижнi занять
    for week_offset in range(4):
        week_start = today - timedelta(weeks=week_offset + 1)
        for day, lessons in SCHEDULE.items():
            lesson_date = week_start + timedelta(days=day)
            if lesson_date > today:
                continue
            for lesson_num, subj_name, _ in lessons:
                if subj_name not in subject_ids:
                    continue
                subj_id = subject_ids[subj_name]
                # Фiксуємо проведене заняття
                await db.execute(
                    """INSERT OR IGNORE INTO conducted_lessons (group_id, subject_id, lesson_date, lesson_number)
                       VALUES (?, ?, ?, ?)""",
                    (group_id, subj_id, lesson_date.isoformat(), lesson_num)
                )
                conducted_count += 1
                # Генеруємо присутнiсть для кожного студента
                for tg_id, name, level in STUDENTS:
                    is_present = should_attend(level)
                    await db.execute(
                        """INSERT INTO attendance
                           (student_id, subject_id, lesson_date, lesson_number, is_present, recorded_by, recorded_at)
                           VALUES (?, ?, ?, ?, ?, ?, ?)""",
                        (tg_id, subj_id, lesson_date.isoformat(), lesson_num,
                         1 if is_present else 0, CURATOR_ID, datetime.now().isoformat())
                    )
                    if not is_present:
                        absences_count += 1
    await db.commit()
    print(f"    Provedenykh zaniat: {conducted_count}")
    print(f"    Propuskiv: {absences_count}")

    await close_db()

    print("\n" + "=" * 60)
    print("DONE! Baza uspishno stvorena.")
    print("=" * 60)
    print(f"\nGrupa: {GROUP_NAME}")
    print(f"Kurator ID: {CURATOR_ID}")
    print(f"Studentiv: {len(STUDENTS)}")
    print(f"Predmetiv: {len(SUBJECTS)}")
    print("\nZapusty bota: python bot.py")


if __name__ == "__main__":
    asyncio.run(seed())
