"""
Сидер для заповнення БД тестовими даними
Створює групу, 10 студентів, розклад, оцінки та відвідуваність

Запуск: python seed_data.py
"""
import asyncio
import random
from datetime import date, timedelta
import sys

sys.path.insert(0, '.')

from src.database.connection import init_db, get_db, close_db
from src.database.queries import (
    create_group, create_user, create_subject, set_grade,
    record_attendance, record_conducted_lesson, add_schedule_item,
    update_group_settings, set_group_curator, confirm_user,
    get_group_by_name
)
from src.database.models import Role, SubjectType, GradeType, WeekType


# Тестові дані: 10 українських імен студентів
STUDENTS = [
    "Коваленко Олександр",
    "Шевченко Марія",
    "Бондаренко Іван",
    "Ткаченко Анастасія",
    "Мельник Дмитро",
    "Кравченко Олена",
    "Петренко Андрій",
    "Сидоренко Юлія",
    "Федоренко Максим",
    "Лисенко Вікторія",
]

# Предмети з датами контрольних
SUBJECTS = [
    {
        "name": "Основи програмування",
        "type": SubjectType.RATED,
        "kr1": 7, "m1": 14, "kr2": 35, "m2": 42  # дні від початку семестру
    },
    {
        "name": "Бази даних",
        "type": SubjectType.RATED,
        "kr1": 10, "m1": 17, "kr2": 38, "m2": 45
    },
    {
        "name": "Комп'ютерні мережі",
        "type": SubjectType.RATED,
        "kr1": 8, "m1": 15, "kr2": 36, "m2": 43
    },
    {
        "name": "Дискретна математика",
        "type": SubjectType.RATED,
        "kr1": 9, "m1": 16, "kr2": 37, "m2": 44
    },
    {
        "name": "Алгоритми та структури даних",
        "type": SubjectType.RATED,
        "kr1": 11, "m1": 18, "kr2": 39, "m2": 46
    },
]

# Розклад на тиждень (номер пари, предмет, аудиторія)
SCHEDULE_NUMERATOR = {
    0: [(1, "Основи програмування", "301"), (2, "Бази даних", "405-к")],  # Понеділок
    1: [(1, "Комп'ютерні мережі", "204"), (2, "Дискретна математика", "312"), (3, "Основи програмування", "301")],
    2: [(2, "Бази даних", "405-к"), (3, "Алгоритми та структури даних", "310")],
    3: [(1, "Комп'ютерні мережі", "204"), (2, "Основи програмування", "301")],
    4: [(1, "Бази даних", "405-к"), (2, "Дискретна математика", "312")],
}

SCHEDULE_DENOMINATOR = {
    0: [(1, "Комп'ютерні мережі", "204"), (2, "Основи програмування", "301")],
    1: [(1, "Бази даних", "405-к"), (2, "Комп'ютерні мережі", "204"), (3, "Дискретна математика", "312")],
    2: [(1, "Основи програмування", "301"), (3, "Алгоритми та структури даних", "310")],
    3: [(1, "Бази даних", "405-к"), (2, "Дискретна математика", "312")],
    4: [(1, "Комп'ютерні мережі", "204"), (2, "Основи програмування", "301"), (3, "Бази даних", "405-к")],
}


async def seed():
    """Заповнення БД тестовими даними"""
    print("=" * 60)
    print("Розклад УКД — Заповнення тестовими даними")
    print("=" * 60)

    # Ініціалізація БД
    await init_db()
    print("✅ База даних ініціалізована")

    db = await get_db()

    # Перевіряємо чи вже є дані
    existing = await get_group_by_name("ІПЗд-22-1")
    if existing:
        print("\n⚠️  Група ІПЗд-22-1 вже існує!")
        answer = input("Видалити існуючі дані і створити нові? (так/ні): ").strip().lower()
        if answer not in ("так", "yes", "y", "т"):
            print("Скасовано")
            await close_db()
            return

        # Видаляємо всі дані
        print("🗑  Видалення існуючих даних...")
        await db.execute("DELETE FROM attendance")
        await db.execute("DELETE FROM grades")
        await db.execute("DELETE FROM conducted_lessons")
        await db.execute("DELETE FROM schedule_template")
        await db.execute("DELETE FROM messages")
        await db.execute("DELETE FROM subjects WHERE group_id = ?", (existing.id,))
        await db.execute("DELETE FROM users WHERE group_id = ?", (existing.id,))
        await db.execute("DELETE FROM groups WHERE id = ?", (existing.id,))
        await db.commit()

    # Створюємо групу
    print("\n📚 Створення групи ІПЗд-22-1...")
    semester_start = date.today() - timedelta(days=30)  # Семестр почався 30 днів тому
    group = await create_group("ІПЗд-22-1")
    await update_group_settings(group.id, WeekType.NUMERATOR, semester_start)
    print(f"   ID групи: {group.id}")
    print(f"   Початок семестру: {semester_start.strftime('%d.%m.%Y')}")

    # Створюємо куратора (fake ID)
    curator_id = 100000001
    print(f"\n👨‍🏫 Куратор (Telegram ID для тесту): {curator_id}")
    await create_user(curator_id, "Іваненко Петро Сергійович", group.id, Role.CURATOR)
    await confirm_user(curator_id)
    await set_group_curator(group.id, curator_id)

    # Створюємо предмети
    print("\n📖 Створення предметів...")
    subject_ids = {}
    for subj in SUBJECTS:
        kr1 = m1 = kr2 = m2 = pass_mid = pass_final = None
        if subj["type"] == SubjectType.RATED:
            kr1 = semester_start + timedelta(days=subj["kr1"])
            m1 = semester_start + timedelta(days=subj["m1"])
            kr2 = semester_start + timedelta(days=subj["kr2"])
            m2 = semester_start + timedelta(days=subj["m2"])
        else:
            pass_mid = semester_start + timedelta(days=subj["pass_mid"])
            pass_final = semester_start + timedelta(days=subj["pass_final"])

        subject = await create_subject(
            group_id=group.id,
            name=subj["name"],
            subject_type=subj["type"],
            kr1_date=kr1, m1_date=m1, kr2_date=kr2, m2_date=m2,
            pass_mid_date=pass_mid, pass_final_date=pass_final
        )
        subject_ids[subj["name"]] = subject.id
        type_name = "рейтинговий" if subj["type"] == SubjectType.RATED else "заліковий"
        print(f"   ✓ {subj['name']} ({type_name})")

    # Створюємо студентів
    print("\n👥 Створення студентів...")
    student_ids = []
    for i, name in enumerate(STUDENTS, start=1):
        # Fake Telegram ID для тесту
        telegram_id = 200000000 + i
        await create_user(telegram_id, name, group.id, Role.STUDENT)
        await confirm_user(telegram_id)
        student_ids.append(telegram_id)
        print(f"   ✓ {name}")

    # Створюємо розклад
    print("\n🗓  Створення розкладу...")
    for day, lessons in SCHEDULE_NUMERATOR.items():
        for lesson_num, subj_name, classroom in lessons:
            await add_schedule_item(
                group_id=group.id,
                week_type=WeekType.NUMERATOR,
                day_of_week=day,
                lesson_number=lesson_num,
                subject_id=subject_ids[subj_name],
                classroom=classroom
            )

    for day, lessons in SCHEDULE_DENOMINATOR.items():
        for lesson_num, subj_name, classroom in lessons:
            await add_schedule_item(
                group_id=group.id,
                week_type=WeekType.DENOMINATOR,
                day_of_week=day,
                lesson_number=lesson_num,
                subject_id=subject_ids[subj_name],
                classroom=classroom
            )
    print("   ✓ Розклад на чисельник і знаменник")

    # Генеруємо оцінки
    print("\n📊 Генерація оцінок...")
    for student_id in student_ids:
        for subj in SUBJECTS:
            subject_id = subject_ids[subj["name"]]

            if subj["type"] == SubjectType.RATED:
                # КР1: 10-20 балів
                kr1_score = random.randint(10, 20)
                await set_grade(student_id, subject_id, GradeType.KR1, kr1_score, curator_id)

                # М1: 15-30 балів
                m1_score = random.randint(15, 30)
                await set_grade(student_id, subject_id, GradeType.M1, m1_score, curator_id)

                # КР2: 8-20 балів (ще не всі написали)
                if random.random() > 0.3:  # 70% вже написали
                    kr2_score = random.randint(8, 20)
                    await set_grade(student_id, subject_id, GradeType.KR2, kr2_score, curator_id)
            else:
                # Заліковий: проміжна КР (20-40)
                if random.random() > 0.2:
                    pass_mid = random.randint(20, 40)
                    await set_grade(student_id, subject_id, GradeType.PASS_MID, pass_mid, curator_id)
    print("   ✓ Оцінки згенеровано")

    # Генеруємо відвідуваність
    print("\n📋 Генерація відвідуваності...")
    # Генеруємо проведені заняття за останні 4 тижні
    for week_offset in range(4):
        for day in range(5):  # Пн-Пт
            lesson_date = semester_start + timedelta(weeks=week_offset, days=day)
            if lesson_date > date.today():
                continue

            # Визначаємо тип тижня
            week_num = (lesson_date - semester_start).days // 7
            week_type = WeekType.NUMERATOR if week_num % 2 == 0 else WeekType.DENOMINATOR
            schedule = SCHEDULE_NUMERATOR if week_type == WeekType.NUMERATOR else SCHEDULE_DENOMINATOR

            if day in schedule:
                for lesson_num, subj_name, _ in schedule[day]:
                    subject_id = subject_ids[subj_name]

                    # Записуємо проведене заняття
                    await record_conducted_lesson(group.id, subject_id, lesson_date, lesson_num)

                    # Генеруємо присутність студентів
                    for student_id in student_ids:
                        # 85% шанс бути присутнім
                        is_present = random.random() > 0.15
                        await record_attendance(
                            student_id, subject_id, lesson_date, lesson_num,
                            is_present, curator_id
                        )

    print("   ✓ Відвідуваність згенерована")

    await close_db()

    print("\n" + "=" * 60)
    print("✅ Тестові дані успішно створено!")
    print("=" * 60)
    print(f"""
Створено:
• Група: ІПЗд-22-1
• Куратор: Telegram ID {curator_id}
• Студентів: {len(STUDENTS)}
• Староста: {STUDENTS[0]}
• Предметів: {len(SUBJECTS)}
• Розклад: чисельник + знаменник
• Оцінки: КР1, М1 (частково КР2)
• Відвідуваність: за останні 4 тижні

Щоб тестувати бота:
1. Запустіть: python bot.py
2. Використайте /quicksetup для швидкого налаштування
   або /start і зареєструйтесь у групу ІПЗд-22-1
3. Використайте /switch для зміни ролі
""")


if __name__ == "__main__":
    asyncio.run(seed())
