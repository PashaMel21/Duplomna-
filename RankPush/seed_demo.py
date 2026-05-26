"""
Сидер для заповнення бази демо-даними
Створює групу, студентів, розклад, оцінки та відвідуваність
"""
import asyncio
import random
import sys
import os
from datetime import date, timedelta

# Фікс кодування для Windows консолі
if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

sys.path.insert(0, '.')

from src.database.connection import init_db, get_db, close_db
from src.database.models import Role, SubjectType, GradeType, WeekType


# ============== КОНФІГУРАЦІЯ ==============

# ID куратора (замінити на реальний Telegram ID)
# Отримати ID: написати боту @userinfobot в Telegram
CURATOR_TELEGRAM_ID = 8116147936

# Назва групи
GROUP_NAME = "ІПЗд-22-1"

# Дата початку семестру (понеділок)
SEMESTER_START = date(2026, 2, 2)

# Студенти (10 осіб, різні за успішністю)
STUDENTS = [
    # (telegram_id, ПІБ, тип: відмінник/хорошист/середняк/двієчник/прогульник)
    (100000001, "Андрієнко Олександр Петрович", "відмінник"),
    (100000002, "Бойко Марія Іванівна", "відмінник"),
    (100000003, "Василенко Дмитро Олегович", "хорошист"),
    (100000004, "Гончаренко Анна Сергіївна", "хорошист"),
    (100000005, "Дорошенко Максим Андрійович", "середняк"),
    (100000006, "Ємельяненко Юлія Вікторівна", "середняк"),
    (100000007, "Захарченко Артем Миколайович", "середняк"),
    (100000008, "Іваненко Катерина Олексіївна", "двієчник"),
    (100000009, "Коваленко Богдан Русланович", "двієчник"),
    (100000010, "Лисенко Софія Дмитрівна", "прогульник"),
]

# Предмети
SUBJECTS = [
    # (назва, тип, має_оцінки)
    ("Основи програмування", SubjectType.RATED, True),
    ("Бази даних", SubjectType.RATED, True),
    ("Комп'ютерні мережі", SubjectType.RATED, True),
    ("Дискретна математика", SubjectType.RATED, True),
    ("Алгоритми та структури даних", SubjectType.RATED, True),
    ("Операційні системи", SubjectType.RATED, True),
]

# Аудиторії
CLASSROOMS = ["101", "205", "310", "415", "Спортзал", "108", "212"]


# ============== ГЕНЕРАЦІЯ ОЦІНОК ==============

def generate_grade(student_type: str, max_score: int) -> int:
    """Генерує оцінку залежно від типу студента"""
    if student_type == "відмінник":
        return random.randint(int(max_score * 0.85), max_score)
    elif student_type == "хорошист":
        return random.randint(int(max_score * 0.70), int(max_score * 0.90))
    elif student_type == "середняк":
        return random.randint(int(max_score * 0.55), int(max_score * 0.75))
    elif student_type == "двієчник":
        return random.randint(int(max_score * 0.30), int(max_score * 0.55))
    else:  # прогульник
        return random.randint(int(max_score * 0.20), int(max_score * 0.45))


def should_attend(student_type: str) -> bool:
    """Визначає чи студент присутній на занятті"""
    probabilities = {
        "відмінник": 0.95,
        "хорошист": 0.90,
        "середняк": 0.80,
        "двієчник": 0.70,
        "прогульник": 0.50,
    }
    return random.random() < probabilities.get(student_type, 0.75)


# ============== ОСНОВНИЙ КОД ==============

async def seed():
    """Заповнення бази демо-даними"""
    print("=" * 60)
    print("Розклад УКД — Заповнення демо-даними")
    print("=" * 60)

    # Ініціалізація БД
    await init_db()
    db = await get_db()
    print("[OK] База даних ініціалізована")

    # Очищення старих даних
    print("\n🗑️  Очищення старих даних...")
    await db.execute("DELETE FROM messages")
    await db.execute("DELETE FROM attendance")
    await db.execute("DELETE FROM conducted_lessons")
    await db.execute("DELETE FROM grades")
    await db.execute("DELETE FROM schedule_template")
    await db.execute("DELETE FROM subjects")
    await db.execute("DELETE FROM users")
    await db.execute("DELETE FROM groups")
    await db.commit()

    # Створення групи
    print(f"\n📚 Створення групи {GROUP_NAME}...")
    await db.execute(
        """INSERT INTO groups (name, curator_id, week_parity_at_start, semester_start_date)
           VALUES (?, ?, ?, ?)""",
        (GROUP_NAME, CURATOR_TELEGRAM_ID, WeekType.NUMERATOR.value, SEMESTER_START.isoformat())
    )
    await db.commit()

    cursor = await db.execute("SELECT id FROM groups WHERE name = ?", (GROUP_NAME,))
    row = await cursor.fetchone()
    group_id = row[0]
    print(f"   ID групи: {group_id}")

    # Створення куратора
    print(f"\n👤 Створення куратора (Telegram ID: {CURATOR_TELEGRAM_ID})...")
    await db.execute(
        """INSERT INTO users (telegram_id, full_name, group_id, role, is_confirmed)
           VALUES (?, ?, ?, ?, ?)""",
        (CURATOR_TELEGRAM_ID, "Куратор Групи КН-23", group_id, Role.CURATOR.value, 1)
    )
    await db.commit()

    # Створення студентів
    print(f"\n👥 Створення студентів ({len(STUDENTS)} осіб)...")
    student_types = {}

    for i, (telegram_id, full_name, student_type) in enumerate(STUDENTS):
        await db.execute(
            """INSERT INTO users (telegram_id, full_name, group_id, role, is_confirmed)
               VALUES (?, ?, ?, ?, ?)""",
            (telegram_id, full_name, group_id, Role.STUDENT.value, 1)
        )
        student_types[telegram_id] = student_type
        print(f"   [+] {full_name}")

    await db.commit()
    print(f"   Створено {len(STUDENTS)} студентів")

    # Створення предметів
    print(f"\n📖 Створення предметів ({len(SUBJECTS)} шт.)...")
    subject_ids = {}
    subjects_with_grades = []

    for name, subject_type, has_grades in SUBJECTS:
        # Дати для рейтингових предметів
        if subject_type == SubjectType.RATED:
            kr1_date = SEMESTER_START + timedelta(days=21)  # через 3 тижні
            m1_date = SEMESTER_START + timedelta(days=42)   # через 6 тижнів
            kr2_date = SEMESTER_START + timedelta(days=70)  # через 10 тижнів
            m2_date = SEMESTER_START + timedelta(days=98)   # через 14 тижнів

            await db.execute(
                """INSERT INTO subjects (group_id, name, type, kr1_date, m1_date, kr2_date, m2_date)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (group_id, name, subject_type.value,
                 kr1_date.isoformat(), m1_date.isoformat(),
                 kr2_date.isoformat(), m2_date.isoformat())
            )
        else:
            pass_mid_date = SEMESTER_START + timedelta(days=49)   # через 7 тижнів
            pass_final_date = SEMESTER_START + timedelta(days=105)  # через 15 тижнів

            await db.execute(
                """INSERT INTO subjects (group_id, name, type, pass_mid_date, pass_final_date)
                   VALUES (?, ?, ?, ?, ?)""",
                (group_id, name, subject_type.value,
                 pass_mid_date.isoformat(), pass_final_date.isoformat())
            )

        cursor = await db.execute("SELECT last_insert_rowid()")
        row = await cursor.fetchone()
        subject_id = row[0]
        subject_ids[name] = subject_id

        if has_grades:
            subjects_with_grades.append((subject_id, name, subject_type))

        print(f"   {name} ({subject_type.value}) — ID: {subject_id}")

    await db.commit()

    # Створення розкладу
    print("\n📅 Створення розкладу...")

    # Розклад на чисельник
    numerator_schedule = [
        # (день, пара, предмет)
        (0, 1, "Математичний аналіз"),
        (0, 2, "Програмування"),
        (0, 3, "Програмування"),
        (1, 1, "Дискретна математика"),
        (1, 2, "Англійська мова"),
        (1, 3, "Історія України"),
        (2, 1, "Математичний аналіз"),
        (2, 2, "Програмування"),
        (3, 1, "Дискретна математика"),
        (3, 2, "Фізичне виховання"),
        (4, 1, "Англійська мова"),
        (4, 2, "Історія України"),
    ]

    # Розклад на знаменник (трохи відрізняється)
    denominator_schedule = [
        (0, 1, "Програмування"),
        (0, 2, "Математичний аналіз"),
        (0, 3, "Дискретна математика"),
        (1, 1, "Англійська мова"),
        (1, 2, "Програмування"),
        (2, 1, "Дискретна математика"),
        (2, 2, "Математичний аналіз"),
        (2, 3, "Історія України"),
        (3, 1, "Фізичне виховання"),
        (3, 2, "Програмування"),
        (4, 1, "Математичний аналіз"),
        (4, 2, "Англійська мова"),
    ]

    lessons_count = 0
    for day, lesson_num, subject_name in numerator_schedule:
        await db.execute(
            """INSERT INTO schedule_template (group_id, week_type, day_of_week, lesson_number, subject_id, classroom)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (group_id, WeekType.NUMERATOR.value, day, lesson_num,
             subject_ids[subject_name], random.choice(CLASSROOMS))
        )
        lessons_count += 1

    for day, lesson_num, subject_name in denominator_schedule:
        await db.execute(
            """INSERT INTO schedule_template (group_id, week_type, day_of_week, lesson_number, subject_id, classroom)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (group_id, WeekType.DENOMINATOR.value, day, lesson_num,
             subject_ids[subject_name], random.choice(CLASSROOMS))
        )
        lessons_count += 1

    await db.commit()
    print(f"   Додано {lessons_count} пар")

    # Генерація оцінок (за перший модуль — КР1 та М1)
    print("\n📝 Генерація оцінок...")
    grades_count = 0

    for subject_id, subject_name, subject_type in subjects_with_grades:
        for telegram_id, full_name, student_type in STUDENTS:
            if subject_type == SubjectType.RATED:
                # КР1 (макс 20 балів)
                kr1_score = generate_grade(student_type, 20)
                await db.execute(
                    """INSERT INTO grades (student_id, subject_id, grade_type, score, recorded_by)
                       VALUES (?, ?, ?, ?, ?)""",
                    (telegram_id, subject_id, GradeType.KR1.value, kr1_score, headman_id)
                )
                grades_count += 1

                # М1 (макс 30 балів)
                m1_score = generate_grade(student_type, 30)
                await db.execute(
                    """INSERT INTO grades (student_id, subject_id, grade_type, score, recorded_by)
                       VALUES (?, ?, ?, ?, ?)""",
                    (telegram_id, subject_id, GradeType.M1.value, m1_score, headman_id)
                )
                grades_count += 1
            else:
                # Проміжна КР для залікового (макс 40 балів)
                pass_mid_score = generate_grade(student_type, 40)
                await db.execute(
                    """INSERT INTO grades (student_id, subject_id, grade_type, score, recorded_by)
                       VALUES (?, ?, ?, ?, ?)""",
                    (telegram_id, subject_id, GradeType.PASS_MID.value, pass_mid_score, headman_id)
                )
                grades_count += 1

    await db.commit()
    print(f"   Виставлено {grades_count} оцінок")

    # Генерація відвідуваності (за останні 6 тижнів)
    print("\n📋 Генерація відвідуваності...")
    attendance_count = 0
    conducted_count = 0

    # Симулюємо 6 тижнів занять
    current_date = SEMESTER_START
    end_date = SEMESTER_START + timedelta(weeks=6)

    while current_date < end_date:
        day_of_week = current_date.weekday()

        # Пропускаємо суботу та неділю
        if day_of_week >= 5:
            current_date += timedelta(days=1)
            continue

        # Визначаємо тип тижня
        weeks_passed = (current_date - SEMESTER_START).days // 7
        week_type = WeekType.NUMERATOR if weeks_passed % 2 == 0 else WeekType.DENOMINATOR

        # Отримуємо розклад на цей день
        schedule = numerator_schedule if week_type == WeekType.NUMERATOR else denominator_schedule
        day_lessons = [(lesson_num, subject_name) for d, lesson_num, subject_name in schedule if d == day_of_week]

        for lesson_num, subject_name in day_lessons:
            subject_id = subject_ids[subject_name]

            # Фіксуємо проведене заняття
            await db.execute(
                """INSERT OR IGNORE INTO conducted_lessons (group_id, subject_id, lesson_date, lesson_number)
                   VALUES (?, ?, ?, ?)""",
                (group_id, subject_id, current_date.isoformat(), lesson_num)
            )
            conducted_count += 1

            # Відвідуваність для кожного студента
            for telegram_id, full_name, student_type in STUDENTS:
                is_present = should_attend(student_type)
                await db.execute(
                    """INSERT OR REPLACE INTO attendance
                       (student_id, subject_id, lesson_date, lesson_number, is_present, recorded_by)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (telegram_id, subject_id, current_date.isoformat(), lesson_num,
                     1 if is_present else 0, headman_id)
                )
                attendance_count += 1

        current_date += timedelta(days=1)

    await db.commit()
    print(f"   Проведено занять: {conducted_count}")
    print(f"   Записів відвідуваності: {attendance_count}")

    await close_db()

    # Підсумок
    print("\n" + "=" * 60)
    print("[OK] Демо-дані успішно створено!")
    print("=" * 60)
    print(f"""
Пiдсумок:
   Група: {GROUP_NAME} (ID: {group_id})
   Куратор Telegram ID: {CURATOR_TELEGRAM_ID}
   Студентiв: {len(STUDENTS)}
   Предметiв: {len(SUBJECTS)}
   Оцiнок: {grades_count}
   Записiв вiдвiдуваностi: {attendance_count}
""")


if __name__ == "__main__":
    asyncio.run(seed())
