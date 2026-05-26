"""
Inline клавіатури
"""
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from src.database.models import Subject, User, GradeType, SubjectType, WeekType, Role


def get_role_select_keyboard() -> InlineKeyboardMarkup:
    """Клавіатура вибору ролі (DEV_MODE)"""
    builder = InlineKeyboardBuilder()

    builder.button(text="👨‍🎓 Студент", callback_data="dev_role:student")
    builder.button(text="👨‍🏫 Куратор", callback_data="dev_role:curator")

    builder.adjust(1)
    return builder.as_markup()


def get_subjects_keyboard(subjects: list[Subject], callback_prefix: str) -> InlineKeyboardMarkup:
    """Клавіатура вибору предмету"""
    builder = InlineKeyboardBuilder()

    for subject in subjects:
        builder.button(
            text=subject.name,
            callback_data=f"{callback_prefix}:{subject.id}"
        )

    builder.adjust(1)  # По одній кнопці в рядок
    return builder.as_markup()


def get_students_keyboard(students: list[User], callback_prefix: str) -> InlineKeyboardMarkup:
    """Клавіатура вибору студента"""
    builder = InlineKeyboardBuilder()

    for student in students:
        builder.button(
            text=student.full_name,
            callback_data=f"{callback_prefix}:{student.telegram_id}"
        )

    builder.adjust(1)
    return builder.as_markup()


def get_grade_types_keyboard(subject_type: SubjectType, callback_prefix: str) -> InlineKeyboardMarkup:
    """Клавіатура вибору типу оцінки"""
    builder = InlineKeyboardBuilder()

    if subject_type == SubjectType.RATED:
        types = [
            (GradeType.KR1, "КР1 (макс. 20)"),
            (GradeType.M1, "Модуль 1 (макс. 30)"),
            (GradeType.KR2, "КР2 (макс. 20)"),
            (GradeType.M2, "Модуль 2 (макс. 30)"),
            (GradeType.EXAM, "Екзамен"),
        ]
    else:
        types = [
            (GradeType.PASS_MID, "Проміжна КР (макс. 40)"),
            (GradeType.PASS_FINAL, "Підсумкова КР (макс. 60)"),
        ]

    for grade_type, label in types:
        builder.button(
            text=label,
            callback_data=f"{callback_prefix}:{grade_type.value}"
        )

    builder.adjust(1)
    return builder.as_markup()


def get_attendance_keyboard(student: User, callback_prefix: str) -> InlineKeyboardMarkup:
    """Клавіатура для відмітки присутності"""
    builder = InlineKeyboardBuilder()

    builder.button(
        text=f"✅ {student.full_name}",
        callback_data=f"{callback_prefix}:present:{student.telegram_id}"
    )
    builder.button(
        text=f"❌ {student.full_name}",
        callback_data=f"{callback_prefix}:absent:{student.telegram_id}"
    )

    builder.adjust(2)
    return builder.as_markup()


def get_subject_type_keyboard() -> InlineKeyboardMarkup:
    """Клавіатура вибору типу предмету"""
    builder = InlineKeyboardBuilder()

    builder.button(text="📊 Рейтинговий (100 балів)", callback_data="subject_type:rated")
    builder.button(text="📝 Заліковий", callback_data="subject_type:pass")

    builder.adjust(1)
    return builder.as_markup()


def get_week_type_inline_keyboard() -> InlineKeyboardMarkup:
    """Inline клавіатура вибору типу тижня"""
    builder = InlineKeyboardBuilder()

    builder.button(text="Чисельник", callback_data="week_type:numerator")
    builder.button(text="Знаменник", callback_data="week_type:denominator")

    builder.adjust(2)
    return builder.as_markup()


def get_lessons_keyboard(max_lessons: int = 8) -> InlineKeyboardMarkup:
    """Клавіатура вибору номера пари"""
    builder = InlineKeyboardBuilder()

    for i in range(1, max_lessons + 1):
        builder.button(text=str(i), callback_data=f"lesson_num:{i}")

    builder.adjust(4)
    return builder.as_markup()


def get_day_keyboard() -> InlineKeyboardMarkup:
    """Inline клавіатура вибору дня"""
    builder = InlineKeyboardBuilder()

    days = [
        ("Пн", 0), ("Вт", 1), ("Ср", 2),
        ("Чт", 3), ("Пт", 4), ("Сб", 5)
    ]

    for name, num in days:
        builder.button(text=name, callback_data=f"day:{num}")

    builder.button(text="✅ Готово", callback_data="day:done")
    builder.adjust(3, 3, 1)
    return builder.as_markup()


def get_pending_users_keyboard(users: list[User]) -> InlineKeyboardMarkup:
    """Клавіатура непідтверджених користувачів"""
    builder = InlineKeyboardBuilder()

    for user in users:
        if not user.is_confirmed:
            builder.button(
                text=f"👤 {user.full_name}",
                callback_data=f"confirm_user:{user.telegram_id}"
            )

    builder.adjust(1)
    return builder.as_markup()


def get_user_confirm_keyboard(user_id: int) -> InlineKeyboardMarkup:
    """Клавіатура підтвердження/відхилення користувача"""
    builder = InlineKeyboardBuilder()

    builder.button(text="✅ Підтвердити", callback_data=f"approve_user:{user_id}")
    builder.button(text="❌ Відхилити", callback_data=f"reject_user:{user_id}")

    builder.adjust(2)
    return builder.as_markup()


def get_back_keyboard(callback_data: str = "back") -> InlineKeyboardMarkup:
    """Клавіатура з кнопкою Назад"""
    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 Назад", callback_data=callback_data)
    return builder.as_markup()


def get_confirm_inline_keyboard(confirm_data: str, cancel_data: str) -> InlineKeyboardMarkup:
    """Inline клавіатура підтвердження"""
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Підтвердити", callback_data=confirm_data)
    builder.button(text="❌ Скасувати", callback_data=cancel_data)
    builder.adjust(2)
    return builder.as_markup()


# ============== CRUD КЛАВІАТУРИ ==============

def get_student_profile_keyboard(student_id: int, is_expelled: bool = False, is_preregistered: bool = False) -> InlineKeyboardMarkup:
    """Клавіатура профілю студента"""
    builder = InlineKeyboardBuilder()

    builder.button(text="✏️ Змінити ПІБ", callback_data=f"student_edit_name:{student_id}")

    if is_preregistered:
        builder.button(text="🗑 Видалити запис", callback_data=f"student_delete_placeholder:{student_id}")
    elif is_expelled:
        builder.button(text="🔄 Поновити", callback_data=f"student_reinstate:{student_id}")
    else:
        builder.button(text="🚫 Відрахувати", callback_data=f"student_expel:{student_id}")

    builder.button(text="🔙 Назад", callback_data="student_back")

    builder.adjust(1)
    return builder.as_markup()


def get_students_manage_keyboard(students: list[User], show_expelled: bool = False) -> InlineKeyboardMarkup:
    """Клавіатура списку студентів для управління"""
    builder = InlineKeyboardBuilder()

    for student in students:
        if student.is_expelled:
            prefix = "🚫 "
        else:
            prefix = ""
        builder.button(
            text=f"{prefix}{student.full_name}",
            callback_data=f"student_profile:{student.telegram_id}"
        )

    if show_expelled:
        builder.button(text="👥 Активні студенти", callback_data="students_active")
    else:
        builder.button(text="🚫 Відраховані", callback_data="students_expelled")

    builder.button(text="➕ Додати студента", callback_data="student_add")

    builder.adjust(1)
    return builder.as_markup()


def get_attend_buttons_keyboard(student_id: int) -> InlineKeyboardMarkup:
    """Клавіатура для відмітки присутності/відсутності одного студента"""
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Присутній", callback_data=f"att_mark:present:{student_id}")
    builder.button(text="❌ Відсутній", callback_data=f"att_mark:absent:{student_id}")
    builder.adjust(2)
    return builder.as_markup()


def get_attendance_date_keyboard() -> InlineKeyboardMarkup:
    """Клавіатура вибору дати для відвідуваності"""
    builder = InlineKeyboardBuilder()
    builder.button(text="📅 Сьогодні", callback_data="att_date:today")
    builder.button(text="✏️ Ввести дату", callback_data="att_date:manual")
    builder.adjust(1)
    return builder.as_markup()


def get_attendance_lessons_keyboard(max_lessons: int = 8) -> InlineKeyboardMarkup:
    """Клавіатура вибору номера пари для відвідуваності"""
    builder = InlineKeyboardBuilder()
    for i in range(1, max_lessons + 1):
        builder.button(text=str(i), callback_data=f"att_lesson:{i}")
    builder.adjust(4)
    return builder.as_markup()


def get_subject_manage_keyboard(subject_id: int, has_grades: bool = False) -> InlineKeyboardMarkup:
    """Клавіатура управління предметом"""
    builder = InlineKeyboardBuilder()

    builder.button(text="✏️ Змінити назву", callback_data=f"subj_edit_name:{subject_id}")
    builder.button(text="📅 Змінити дати", callback_data=f"subj_edit_dates:{subject_id}")

    if has_grades:
        builder.button(text="🗑 Видалити (з даними)", callback_data=f"subj_delete_force:{subject_id}")
    else:
        builder.button(text="🗑 Видалити", callback_data=f"subj_delete:{subject_id}")

    builder.button(text="🔙 Назад", callback_data="subj_back")

    builder.adjust(1)
    return builder.as_markup()


def get_subjects_list_keyboard(subjects: list, callback_prefix: str = "subj_manage") -> InlineKeyboardMarkup:
    """Клавіатура списку предметів"""
    builder = InlineKeyboardBuilder()

    for subject in subjects:
        type_emoji = "📊" if subject.type.value == "rated" else "📝"
        builder.button(
            text=f"{type_emoji} {subject.name}",
            callback_data=f"{callback_prefix}:{subject.id}"
        )

    builder.button(text="➕ Додати предмет", callback_data="subj_add")

    builder.adjust(1)
    return builder.as_markup()


def get_schedule_day_keyboard(items: list, day: int) -> InlineKeyboardMarkup:
    """Клавіатура розкладу на день"""
    builder = InlineKeyboardBuilder()

    for item in items:
        builder.button(
            text=f"🗑 {item.lesson_number}. {item.subject_name}",
            callback_data=f"sched_del:{item.id}"
        )

    builder.button(text="➕ Додати пару", callback_data=f"sched_add:{day}")
    builder.button(text="🔙 Назад", callback_data="sched_back")

    builder.adjust(1)
    return builder.as_markup()


def get_schedule_week_keyboard() -> InlineKeyboardMarkup:
    """Клавіатура вибору дня для розкладу"""
    builder = InlineKeyboardBuilder()

    days = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб"]
    for i, name in enumerate(days):
        builder.button(text=name, callback_data=f"sched_day:{i}")

    builder.button(text="🔙 Назад", callback_data="sched_back_main")

    builder.adjust(3, 3, 1)
    return builder.as_markup()
