"""
Підключення до SQLite бази даних
"""
import aiosqlite
from src.config import DB_PATH

_db_connection = None


async def get_db() -> aiosqlite.Connection:
    """Отримати підключення до БД"""
    global _db_connection
    if _db_connection is None:
        _db_connection = await aiosqlite.connect(DB_PATH)
        _db_connection.row_factory = aiosqlite.Row
    return _db_connection


async def close_db():
    """Закрити підключення до БД"""
    global _db_connection
    if _db_connection:
        await _db_connection.close()
        _db_connection = None


async def init_db():
    """Ініціалізація бази даних — створення таблиць"""
    db = await get_db()

    await db.executescript("""
        -- Групи
        CREATE TABLE IF NOT EXISTS groups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            curator_id INTEGER,
            week_parity_at_start TEXT DEFAULT 'numerator',  -- numerator або denominator
            semester_start_date TEXT  -- формат YYYY-MM-DD
        );

        -- Користувачі (студенти, старости)
        CREATE TABLE IF NOT EXISTS users (
            telegram_id INTEGER PRIMARY KEY,
            full_name TEXT NOT NULL,
            group_id INTEGER,
            role TEXT DEFAULT 'student',  -- student, headman, curator
            is_confirmed INTEGER DEFAULT 0,
            is_expelled INTEGER DEFAULT 0,  -- відрахований (заблокований)
            registered_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (group_id) REFERENCES groups(id)
        );

        -- Предмети
        CREATE TABLE IF NOT EXISTS subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            type TEXT NOT NULL,  -- rated (рейтинговий) або pass (заліковий)
            -- Дати для рейтингових предметів
            kr1_date TEXT,
            m1_date TEXT,
            kr2_date TEXT,
            m2_date TEXT,
            -- Дати для залікових предметів
            pass_mid_date TEXT,
            pass_final_date TEXT,
            FOREIGN KEY (group_id) REFERENCES groups(id)
        );

        -- Шаблон розкладу
        CREATE TABLE IF NOT EXISTS schedule_template (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            week_type TEXT NOT NULL,  -- numerator або denominator
            day_of_week INTEGER NOT NULL,  -- 0=пн, 1=вт, ..., 5=сб
            lesson_number INTEGER NOT NULL,  -- 1, 2, 3...
            subject_id INTEGER NOT NULL,
            classroom TEXT,
            FOREIGN KEY (group_id) REFERENCES groups(id),
            FOREIGN KEY (subject_id) REFERENCES subjects(id),
            UNIQUE(group_id, week_type, day_of_week, lesson_number)
        );

        -- Оцінки
        CREATE TABLE IF NOT EXISTS grades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            subject_id INTEGER NOT NULL,
            grade_type TEXT NOT NULL,  -- kr1, m1, kr2, m2, exam, pass_mid, pass_final
            score INTEGER NOT NULL,
            recorded_by INTEGER NOT NULL,
            recorded_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES users(telegram_id),
            FOREIGN KEY (subject_id) REFERENCES subjects(id),
            FOREIGN KEY (recorded_by) REFERENCES users(telegram_id),
            UNIQUE(student_id, subject_id, grade_type)
        );

        -- Відвідуваність
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            subject_id INTEGER NOT NULL,
            lesson_date TEXT NOT NULL,
            lesson_number INTEGER NOT NULL,
            is_present INTEGER NOT NULL,  -- 1 = присутній, 0 = відсутній
            recorded_by INTEGER NOT NULL,
            recorded_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES users(telegram_id),
            FOREIGN KEY (subject_id) REFERENCES subjects(id),
            FOREIGN KEY (recorded_by) REFERENCES users(telegram_id),
            UNIQUE(student_id, subject_id, lesson_date, lesson_number)
        );

        -- Проведені заняття (для підрахунку % пропусків)
        CREATE TABLE IF NOT EXISTS conducted_lessons (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            subject_id INTEGER NOT NULL,
            lesson_date TEXT NOT NULL,
            lesson_number INTEGER NOT NULL,
            FOREIGN KEY (group_id) REFERENCES groups(id),
            FOREIGN KEY (subject_id) REFERENCES subjects(id),
            UNIQUE(group_id, subject_id, lesson_date, lesson_number)
        );

        -- Повідомлення
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender_id INTEGER NOT NULL,
            receiver_id INTEGER NOT NULL,
            text TEXT NOT NULL,
            sent_at TEXT DEFAULT CURRENT_TIMESTAMP,
            is_read INTEGER DEFAULT 0,
            FOREIGN KEY (sender_id) REFERENCES users(telegram_id),
            FOREIGN KEY (receiver_id) REFERENCES users(telegram_id)
        );

        -- Індекси для швидкості
        CREATE INDEX IF NOT EXISTS idx_users_group ON users(group_id);
        CREATE INDEX IF NOT EXISTS idx_subjects_group ON subjects(group_id);
        CREATE INDEX IF NOT EXISTS idx_grades_student ON grades(student_id);
        CREATE INDEX IF NOT EXISTS idx_grades_subject ON grades(subject_id);
        CREATE INDEX IF NOT EXISTS idx_attendance_student ON attendance(student_id);
        CREATE INDEX IF NOT EXISTS idx_attendance_subject ON attendance(subject_id);
        CREATE INDEX IF NOT EXISTS idx_schedule_group ON schedule_template(group_id);
        CREATE INDEX IF NOT EXISTS idx_messages_receiver ON messages(receiver_id, is_read);
    """)

    await db.commit()
