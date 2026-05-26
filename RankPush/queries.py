"""
Запити до бази даних
"""
from datetime import date, datetime
from typing import Optional
from .connection import get_db
from .models import (
    User, Group, Subject, ScheduleItem, Grade, AttendanceRecord, Message,
    Role, SubjectType, GradeType, WeekType
)


# ============== USERS ==============

async def get_user(telegram_id: int) -> Optional[User]:
    """Отримати користувача за telegram_id"""
    db = await get_db()
    cursor = await db.execute(
        "SELECT * FROM users WHERE telegram_id = ?",
        (telegram_id,)
    )
    row = await cursor.fetchone()
    if not row:
        return None
    return User(
        telegram_id=row["telegram_id"],
        full_name=row["full_name"],
        group_id=row["group_id"],
        role=Role(row["role"]),
        is_confirmed=bool(row["is_confirmed"]),
        is_expelled=bool(row["is_expelled"]) if "is_expelled" in row.keys() else False,
        registered_at=datetime.fromisoformat(row["registered_at"])
    )


async def create_user(telegram_id: int, full_name: str, group_id: int, role: Role = Role.STUDENT) -> User:
    """Створити нового користувача"""
    db = await get_db()
    await db.execute(
        """INSERT INTO users (telegram_id, full_name, group_id, role, is_confirmed)
           VALUES (?, ?, ?, ?, ?)""",
        (telegram_id, full_name, group_id, role.value, 0)
    )
    await db.commit()
    return await get_user(telegram_id)


async def confirm_user(telegram_id: int):
    """Підтвердити реєстрацію користувача"""
    db = await get_db()
    await db.execute(
        "UPDATE users SET is_confirmed = 1 WHERE telegram_id = ?",
        (telegram_id,)
    )
    await db.commit()


async def set_user_role(telegram_id: int, role: Role):
    """Встановити роль користувача"""
    db = await get_db()
    await db.execute(
        "UPDATE users SET role = ? WHERE telegram_id = ?",
        (role.value, telegram_id)
    )
    await db.commit()


async def get_users_by_group(group_id: int, confirmed_only: bool = True, include_expelled: bool = False) -> list[User]:
    """Отримати всіх користувачів групи"""
    db = await get_db()
    query = "SELECT * FROM users WHERE group_id = ?"
    if confirmed_only:
        query += " AND is_confirmed = 1"
    if not include_expelled:
        query += " AND (is_expelled = 0 OR is_expelled IS NULL)"
    query += " ORDER BY full_name"
    cursor = await db.execute(query, (group_id,))
    rows = await cursor.fetchall()
    return [
        User(
            telegram_id=row["telegram_id"],
            full_name=row["full_name"],
            group_id=row["group_id"],
            role=Role(row["role"]),
            is_confirmed=bool(row["is_confirmed"]),
            is_expelled=bool(row["is_expelled"]) if "is_expelled" in row.keys() else False,
            registered_at=datetime.fromisoformat(row["registered_at"])
        )
        for row in rows
    ]


async def get_students_by_group(group_id: int) -> list[User]:
    """Отримати студентів групи (без куратора)"""
    users = await get_users_by_group(group_id)
    return [u for u in users if u.role == Role.STUDENT]


async def get_pending_users(group_id: int) -> list[User]:
    """Отримати непідтверджених користувачів групи"""
    return await get_users_by_group(group_id, confirmed_only=False)


# ============== GROUPS ==============

async def get_group(group_id: int) -> Optional[Group]:
    """Отримати групу за ID"""
    db = await get_db()
    cursor = await db.execute("SELECT * FROM groups WHERE id = ?", (group_id,))
    row = await cursor.fetchone()
    if not row:
        return None
    return Group(
        id=row["id"],
        name=row["name"],
        curator_id=row["curator_id"],
        week_parity_at_start=WeekType(row["week_parity_at_start"]) if row["week_parity_at_start"] else WeekType.NUMERATOR,
        semester_start_date=date.fromisoformat(row["semester_start_date"]) if row["semester_start_date"] else None
    )


async def get_group_by_name(name: str) -> Optional[Group]:
    """Отримати групу за назвою"""
    db = await get_db()
    cursor = await db.execute("SELECT * FROM groups WHERE name = ?", (name,))
    row = await cursor.fetchone()
    if not row:
        return None
    return Group(
        id=row["id"],
        name=row["name"],
        curator_id=row["curator_id"],
        week_parity_at_start=WeekType(row["week_parity_at_start"]) if row["week_parity_at_start"] else WeekType.NUMERATOR,
        semester_start_date=date.fromisoformat(row["semester_start_date"]) if row["semester_start_date"] else None
    )


async def get_group_by_curator(curator_id: int) -> Optional[Group]:
    """Отримати групу куратора"""
    db = await get_db()
    cursor = await db.execute("SELECT * FROM groups WHERE curator_id = ?", (curator_id,))
    row = await cursor.fetchone()
    if not row:
        return None
    return Group(
        id=row["id"],
        name=row["name"],
        curator_id=row["curator_id"],
        week_parity_at_start=WeekType(row["week_parity_at_start"]) if row["week_parity_at_start"] else WeekType.NUMERATOR,
        semester_start_date=date.fromisoformat(row["semester_start_date"]) if row["semester_start_date"] else None
    )


async def create_group(name: str, curator_id: int = None) -> Group:
    """Створити нову групу"""
    db = await get_db()
    cursor = await db.execute(
        "INSERT INTO groups (name, curator_id) VALUES (?, ?)",
        (name, curator_id)
    )
    await db.commit()
    return await get_group(cursor.lastrowid)


async def update_group_settings(group_id: int, week_parity: WeekType = None, semester_start: date = None):
    """Оновити налаштування групи"""
    db = await get_db()
    updates = []
    params = []
    if week_parity:
        updates.append("week_parity_at_start = ?")
        params.append(week_parity.value)
    if semester_start:
        updates.append("semester_start_date = ?")
        params.append(semester_start.isoformat())
    if updates:
        params.append(group_id)
        await db.execute(
            f"UPDATE groups SET {', '.join(updates)} WHERE id = ?",
            params
        )
        await db.commit()


async def set_group_curator(group_id: int, curator_id: int):
    """Встановити куратора групи"""
    db = await get_db()
    await db.execute(
        "UPDATE groups SET curator_id = ? WHERE id = ?",
        (curator_id, group_id)
    )
    await db.commit()


# ============== SUBJECTS ==============

async def get_subject(subject_id: int) -> Optional[Subject]:
    """Отримати предмет за ID"""
    db = await get_db()
    cursor = await db.execute("SELECT * FROM subjects WHERE id = ?", (subject_id,))
    row = await cursor.fetchone()
    if not row:
        return None
    return _row_to_subject(row)


async def get_subjects_by_group(group_id: int) -> list[Subject]:
    """Отримати всі предмети групи"""
    db = await get_db()
    cursor = await db.execute(
        "SELECT * FROM subjects WHERE group_id = ? ORDER BY name",
        (group_id,)
    )
    rows = await cursor.fetchall()
    return [_row_to_subject(row) for row in rows]


async def get_rated_subjects(group_id: int) -> list[Subject]:
    """Отримати рейтингові предмети групи"""
    db = await get_db()
    cursor = await db.execute(
        "SELECT * FROM subjects WHERE group_id = ? AND type = 'rated' ORDER BY name",
        (group_id,)
    )
    rows = await cursor.fetchall()
    return [_row_to_subject(row) for row in rows]


async def create_subject(
    group_id: int,
    name: str,
    subject_type: SubjectType,
    kr1_date: date = None,
    m1_date: date = None,
    kr2_date: date = None,
    m2_date: date = None,
    pass_mid_date: date = None,
    pass_final_date: date = None
) -> Subject:
    """Створити новий предмет"""
    db = await get_db()
    cursor = await db.execute(
        """INSERT INTO subjects
           (group_id, name, type, kr1_date, m1_date, kr2_date, m2_date, pass_mid_date, pass_final_date)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            group_id, name, subject_type.value,
            kr1_date.isoformat() if kr1_date else None,
            m1_date.isoformat() if m1_date else None,
            kr2_date.isoformat() if kr2_date else None,
            m2_date.isoformat() if m2_date else None,
            pass_mid_date.isoformat() if pass_mid_date else None,
            pass_final_date.isoformat() if pass_final_date else None
        )
    )
    await db.commit()
    return await get_subject(cursor.lastrowid)


async def has_grades(subject_id: int) -> bool:
    """Перевірити чи є оцінки по предмету"""
    db = await get_db()
    cursor = await db.execute(
        "SELECT COUNT(*) FROM grades WHERE subject_id = ?",
        (subject_id,)
    )
    row = await cursor.fetchone()
    return row[0] > 0


async def delete_subject(subject_id: int):
    """Видалити предмет (тільки якщо немає оцінок)"""
    db = await get_db()
    await db.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))
    await db.commit()


def _row_to_subject(row) -> Subject:
    """Конвертувати рядок БД в Subject"""
    return Subject(
        id=row["id"],
        group_id=row["group_id"],
        name=row["name"],
        type=SubjectType(row["type"]),
        kr1_date=date.fromisoformat(row["kr1_date"]) if row["kr1_date"] else None,
        m1_date=date.fromisoformat(row["m1_date"]) if row["m1_date"] else None,
        kr2_date=date.fromisoformat(row["kr2_date"]) if row["kr2_date"] else None,
        m2_date=date.fromisoformat(row["m2_date"]) if row["m2_date"] else None,
        pass_mid_date=date.fromisoformat(row["pass_mid_date"]) if row["pass_mid_date"] else None,
        pass_final_date=date.fromisoformat(row["pass_final_date"]) if row["pass_final_date"] else None
    )


# ============== SCHEDULE ==============

async def get_schedule_for_day(group_id: int, week_type: WeekType, day_of_week: int) -> list[ScheduleItem]:
    """Отримати розклад на день"""
    db = await get_db()
    cursor = await db.execute(
        """SELECT st.*, s.name as subject_name
           FROM schedule_template st
           JOIN subjects s ON st.subject_id = s.id
           WHERE st.group_id = ? AND st.week_type = ? AND st.day_of_week = ?
           ORDER BY st.lesson_number""",
        (group_id, week_type.value, day_of_week)
    )
    rows = await cursor.fetchall()
    return [_row_to_schedule(row) for row in rows]


async def get_schedule_for_week(group_id: int, week_type: WeekType) -> list[ScheduleItem]:
    """Отримати розклад на тиждень"""
    db = await get_db()
    cursor = await db.execute(
        """SELECT st.*, s.name as subject_name
           FROM schedule_template st
           JOIN subjects s ON st.subject_id = s.id
           WHERE st.group_id = ? AND st.week_type = ?
           ORDER BY st.day_of_week, st.lesson_number""",
        (group_id, week_type.value)
    )
    rows = await cursor.fetchall()
    return [_row_to_schedule(row) for row in rows]


async def add_schedule_item(
    group_id: int,
    week_type: WeekType,
    day_of_week: int,
    lesson_number: int,
    subject_id: int,
    classroom: str = None
):
    """Додати пару в розклад"""
    db = await get_db()
    await db.execute(
        """INSERT OR REPLACE INTO schedule_template
           (group_id, week_type, day_of_week, lesson_number, subject_id, classroom)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (group_id, week_type.value, day_of_week, lesson_number, subject_id, classroom)
    )
    await db.commit()


async def clear_schedule(group_id: int, week_type: WeekType = None):
    """Очистити розклад групи"""
    db = await get_db()
    if week_type:
        await db.execute(
            "DELETE FROM schedule_template WHERE group_id = ? AND week_type = ?",
            (group_id, week_type.value)
        )
    else:
        await db.execute(
            "DELETE FROM schedule_template WHERE group_id = ?",
            (group_id,)
        )
    await db.commit()


def _row_to_schedule(row) -> ScheduleItem:
    """Конвертувати рядок БД в ScheduleItem"""
    return ScheduleItem(
        id=row["id"],
        group_id=row["group_id"],
        week_type=WeekType(row["week_type"]),
        day_of_week=row["day_of_week"],
        lesson_number=row["lesson_number"],
        subject_id=row["subject_id"],
        classroom=row["classroom"],
        subject_name=row["subject_name"] if "subject_name" in row.keys() else None
    )


# ============== GRADES ==============

async def get_student_grades(student_id: int, subject_id: int = None) -> list[Grade]:
    """Отримати оцінки студента"""
    db = await get_db()
    query = "SELECT * FROM grades WHERE student_id = ?"
    params = [student_id]
    if subject_id:
        query += " AND subject_id = ?"
        params.append(subject_id)
    cursor = await db.execute(query, params)
    rows = await cursor.fetchall()
    return [_row_to_grade(row) for row in rows]


async def get_grade(student_id: int, subject_id: int, grade_type: GradeType) -> Optional[Grade]:
    """Отримати конкретну оцінку"""
    db = await get_db()
    cursor = await db.execute(
        "SELECT * FROM grades WHERE student_id = ? AND subject_id = ? AND grade_type = ?",
        (student_id, subject_id, grade_type.value)
    )
    row = await cursor.fetchone()
    if not row:
        return None
    return _row_to_grade(row)


async def set_grade(student_id: int, subject_id: int, grade_type: GradeType, score: int, recorded_by: int):
    """Виставити оцінку"""
    db = await get_db()
    await db.execute(
        """INSERT OR REPLACE INTO grades (student_id, subject_id, grade_type, score, recorded_by)
           VALUES (?, ?, ?, ?, ?)""",
        (student_id, subject_id, grade_type.value, score, recorded_by)
    )
    await db.commit()


async def get_subject_grades(subject_id: int) -> list[Grade]:
    """Отримати всі оцінки по предмету"""
    db = await get_db()
    cursor = await db.execute(
        "SELECT * FROM grades WHERE subject_id = ?",
        (subject_id,)
    )
    rows = await cursor.fetchall()
    return [_row_to_grade(row) for row in rows]


def _row_to_grade(row) -> Grade:
    """Конвертувати рядок БД в Grade"""
    return Grade(
        id=row["id"],
        student_id=row["student_id"],
        subject_id=row["subject_id"],
        grade_type=GradeType(row["grade_type"]),
        score=row["score"],
        recorded_by=row["recorded_by"],
        recorded_at=datetime.fromisoformat(row["recorded_at"])
    )


# ============== ATTENDANCE ==============

async def get_student_attendance(student_id: int, subject_id: int = None) -> list[AttendanceRecord]:
    """Отримати відвідуваність студента"""
    db = await get_db()
    query = "SELECT * FROM attendance WHERE student_id = ?"
    params = [student_id]
    if subject_id:
        query += " AND subject_id = ?"
        params.append(subject_id)
    cursor = await db.execute(query, params)
    rows = await cursor.fetchall()
    return [_row_to_attendance(row) for row in rows]


async def record_attendance(
    student_id: int,
    subject_id: int,
    lesson_date: date,
    lesson_number: int,
    is_present: bool,
    recorded_by: int
):
    """Записати відвідуваність"""
    db = await get_db()
    await db.execute(
        """INSERT OR REPLACE INTO attendance
           (student_id, subject_id, lesson_date, lesson_number, is_present, recorded_by)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (student_id, subject_id, lesson_date.isoformat(), lesson_number, int(is_present), recorded_by)
    )
    await db.commit()


async def record_conducted_lesson(group_id: int, subject_id: int, lesson_date: date, lesson_number: int):
    """Записати проведене заняття"""
    db = await get_db()
    await db.execute(
        """INSERT OR IGNORE INTO conducted_lessons (group_id, subject_id, lesson_date, lesson_number)
           VALUES (?, ?, ?, ?)""",
        (group_id, subject_id, lesson_date.isoformat(), lesson_number)
    )
    await db.commit()


async def get_conducted_lessons_count(group_id: int, subject_id: int) -> int:
    """Отримати кількість проведених занять по предмету"""
    db = await get_db()
    cursor = await db.execute(
        "SELECT COUNT(*) FROM conducted_lessons WHERE group_id = ? AND subject_id = ?",
        (group_id, subject_id)
    )
    row = await cursor.fetchone()
    return row[0]


async def get_student_absences_count(student_id: int, subject_id: int) -> int:
    """Отримати кількість пропусків студента по предмету"""
    db = await get_db()
    cursor = await db.execute(
        "SELECT COUNT(*) FROM attendance WHERE student_id = ? AND subject_id = ? AND is_present = 0",
        (student_id, subject_id)
    )
    row = await cursor.fetchone()
    return row[0]


def _row_to_attendance(row) -> AttendanceRecord:
    """Конвертувати рядок БД в AttendanceRecord"""
    return AttendanceRecord(
        id=row["id"],
        student_id=row["student_id"],
        subject_id=row["subject_id"],
        lesson_date=date.fromisoformat(row["lesson_date"]),
        lesson_number=row["lesson_number"],
        is_present=bool(row["is_present"]),
        recorded_by=row["recorded_by"],
        recorded_at=datetime.fromisoformat(row["recorded_at"])
    )


# ============== MESSAGES ==============

async def send_message(sender_id: int, receiver_id: int, text: str) -> Message:
    """Надіслати повідомлення"""
    db = await get_db()
    cursor = await db.execute(
        "INSERT INTO messages (sender_id, receiver_id, text) VALUES (?, ?, ?)",
        (sender_id, receiver_id, text)
    )
    await db.commit()
    return await get_message(cursor.lastrowid)


async def get_message(message_id: int) -> Optional[Message]:
    """Отримати повідомлення за ID"""
    db = await get_db()
    cursor = await db.execute("SELECT * FROM messages WHERE id = ?", (message_id,))
    row = await cursor.fetchone()
    if not row:
        return None
    return _row_to_message(row)


async def get_unread_messages(receiver_id: int) -> list[Message]:
    """Отримати непрочитані повідомлення"""
    db = await get_db()
    cursor = await db.execute(
        "SELECT * FROM messages WHERE receiver_id = ? AND is_read = 0 ORDER BY sent_at",
        (receiver_id,)
    )
    rows = await cursor.fetchall()
    return [_row_to_message(row) for row in rows]


async def mark_message_read(message_id: int):
    """Позначити повідомлення як прочитане"""
    db = await get_db()
    await db.execute("UPDATE messages SET is_read = 1 WHERE id = ?", (message_id,))
    await db.commit()


async def mark_all_read(receiver_id: int):
    """Позначити всі повідомлення як прочитані"""
    db = await get_db()
    await db.execute("UPDATE messages SET is_read = 1 WHERE receiver_id = ?", (receiver_id,))
    await db.commit()


def _row_to_message(row) -> Message:
    """Конвертувати рядок БД в Message"""
    return Message(
        id=row["id"],
        sender_id=row["sender_id"],
        receiver_id=row["receiver_id"],
        text=row["text"],
        sent_at=datetime.fromisoformat(row["sent_at"]),
        is_read=bool(row["is_read"])
    )


# ============== DEADLINES ==============

async def get_upcoming_deadlines(group_id: int, days: int = 7) -> list[tuple[Subject, str, date]]:
    """Отримати найближчі дедлайни групи (предмет, тип, дата)"""
    from datetime import timedelta

    subjects = await get_subjects_by_group(group_id)
    today = date.today()
    end_date = today + timedelta(days=days)
    deadlines = []

    for subject in subjects:
        if subject.type == SubjectType.RATED:
            for dt, name in [
                (subject.kr1_date, "КР1"),
                (subject.m1_date, "М1"),
                (subject.kr2_date, "КР2"),
                (subject.m2_date, "М2")
            ]:
                if dt and today <= dt <= end_date:
                    deadlines.append((subject, name, dt))
        else:
            for dt, name in [
                (subject.pass_mid_date, "Проміжна КР"),
                (subject.pass_final_date, "Підсумкова КР")
            ]:
                if dt and today <= dt <= end_date:
                    deadlines.append((subject, name, dt))

    deadlines.sort(key=lambda x: x[2])
    return deadlines


# ============== CRUD: USERS ==============

async def update_user_name(telegram_id: int, new_name: str):
    """Оновити ПІБ користувача"""
    db = await get_db()
    await db.execute(
        "UPDATE users SET full_name = ? WHERE telegram_id = ?",
        (new_name, telegram_id)
    )
    await db.commit()


async def expel_user(telegram_id: int):
    """Відрахувати студента (заблокувати)"""
    db = await get_db()
    await db.execute(
        "UPDATE users SET is_expelled = 1, role = 'student' WHERE telegram_id = ?",
        (telegram_id,)
    )
    await db.commit()


async def reinstate_user(telegram_id: int):
    """Поновити студента"""
    db = await get_db()
    await db.execute(
        "UPDATE users SET is_expelled = 0 WHERE telegram_id = ?",
        (telegram_id,)
    )
    await db.commit()


async def get_next_fake_student_id() -> int:
    """Отримати наступний псевдо-ID для вигаданого студента (100000001, 100000002, ...)"""
    db = await get_db()
    cursor = await db.execute(
        "SELECT MAX(telegram_id) FROM users WHERE telegram_id >= 100000000 AND telegram_id < 1000000000"
    )
    row = await cursor.fetchone()
    current_max = row[0] if row[0] else 100000000
    return current_max + 1


async def find_preregistered_by_name(full_name: str) -> Optional[User]:
    """Знайти placeholder-студента за ПІБ (по всіх групах)"""
    db = await get_db()
    cursor = await db.execute(
        """SELECT * FROM users
           WHERE full_name = ? AND is_confirmed = 1 AND telegram_id < 0
           AND (is_expelled = 0 OR is_expelled IS NULL)""",
        (full_name,)
    )
    row = await cursor.fetchone()
    if not row:
        return None
    return User(
        telegram_id=row["telegram_id"],
        full_name=row["full_name"],
        group_id=row["group_id"],
        role=Role(row["role"]),
        is_confirmed=bool(row["is_confirmed"]),
        is_expelled=bool(row["is_expelled"]) if "is_expelled" in row.keys() else False,
        registered_at=datetime.fromisoformat(row["registered_at"])
    )


async def claim_preregistered_student(placeholder_id: int, real_telegram_id: int):
    """Прив'язати реальний telegram_id до placeholder-запису"""
    db = await get_db()
    await db.execute(
        "UPDATE users SET telegram_id = ? WHERE telegram_id = ?",
        (real_telegram_id, placeholder_id)
    )
    await db.commit()


async def get_expelled_users(group_id: int) -> list[User]:
    """Отримати відрахованих студентів"""
    db = await get_db()
    cursor = await db.execute(
        "SELECT * FROM users WHERE group_id = ? AND is_expelled = 1 ORDER BY full_name",
        (group_id,)
    )
    rows = await cursor.fetchall()
    return [
        User(
            telegram_id=row["telegram_id"],
            full_name=row["full_name"],
            group_id=row["group_id"],
            role=Role(row["role"]),
            is_confirmed=bool(row["is_confirmed"]),
            is_expelled=True,
            registered_at=datetime.fromisoformat(row["registered_at"])
        )
        for row in rows
    ]


# ============== CRUD: SUBJECTS ==============

async def update_subject(
    subject_id: int,
    name: str = None,
    kr1_date: date = None,
    m1_date: date = None,
    kr2_date: date = None,
    m2_date: date = None,
    pass_mid_date: date = None,
    pass_final_date: date = None
):
    """Оновити предмет"""
    db = await get_db()
    updates = []
    params = []

    if name is not None:
        updates.append("name = ?")
        params.append(name)
    if kr1_date is not None:
        updates.append("kr1_date = ?")
        params.append(kr1_date.isoformat() if kr1_date else None)
    if m1_date is not None:
        updates.append("m1_date = ?")
        params.append(m1_date.isoformat() if m1_date else None)
    if kr2_date is not None:
        updates.append("kr2_date = ?")
        params.append(kr2_date.isoformat() if kr2_date else None)
    if m2_date is not None:
        updates.append("m2_date = ?")
        params.append(m2_date.isoformat() if m2_date else None)
    if pass_mid_date is not None:
        updates.append("pass_mid_date = ?")
        params.append(pass_mid_date.isoformat() if pass_mid_date else None)
    if pass_final_date is not None:
        updates.append("pass_final_date = ?")
        params.append(pass_final_date.isoformat() if pass_final_date else None)

    if updates:
        params.append(subject_id)
        await db.execute(
            f"UPDATE subjects SET {', '.join(updates)} WHERE id = ?",
            params
        )
        await db.commit()


async def delete_subject_cascade(subject_id: int):
    """Видалити предмет з усіма пов'язаними даними"""
    db = await get_db()
    # Видаляємо оцінки
    await db.execute("DELETE FROM grades WHERE subject_id = ?", (subject_id,))
    # Видаляємо відвідуваність
    await db.execute("DELETE FROM attendance WHERE subject_id = ?", (subject_id,))
    # Видаляємо проведені заняття
    await db.execute("DELETE FROM conducted_lessons WHERE subject_id = ?", (subject_id,))
    # Видаляємо розклад
    await db.execute("DELETE FROM schedule_template WHERE subject_id = ?", (subject_id,))
    # Видаляємо сам предмет
    await db.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))
    await db.commit()


# ============== CRUD: SCHEDULE ==============

async def delete_schedule_item(item_id: int):
    """Видалити пару з розкладу"""
    db = await get_db()
    await db.execute("DELETE FROM schedule_template WHERE id = ?", (item_id,))
    await db.commit()


async def clear_day_schedule(group_id: int, week_type: WeekType, day_of_week: int):
    """Очистити розклад на день"""
    db = await get_db()
    await db.execute(
        "DELETE FROM schedule_template WHERE group_id = ? AND week_type = ? AND day_of_week = ?",
        (group_id, week_type.value, day_of_week)
    )
    await db.commit()


async def get_schedule_item(item_id: int) -> Optional[ScheduleItem]:
    """Отримати пару за ID"""
    db = await get_db()
    cursor = await db.execute(
        """SELECT st.*, s.name as subject_name
           FROM schedule_template st
           JOIN subjects s ON st.subject_id = s.id
           WHERE st.id = ?""",
        (item_id,)
    )
    row = await cursor.fetchone()
    if not row:
        return None
    return _row_to_schedule(row)
