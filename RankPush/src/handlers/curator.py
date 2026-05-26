"""
Обробники для куратора: журнал групи, звіти, розсилки, предмети
"""
from datetime import date
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from src.database.queries import (
    get_user, get_group, get_group_by_curator, get_students_by_group,
    get_subjects_by_group, get_pending_users, confirm_user,
    create_subject, update_group_settings,
    set_grade, record_attendance, record_conducted_lesson, create_user,
    send_message as db_send_message
)
from src.database.models import Role, SubjectType, WeekType, GradeType
from src.services.grades import GradeService
from src.services.attendance import AttendanceService
from src.services.notifications import NotificationService
from src.services.export import export_grades_journal
from src.states.fsm import (
    SubjectInputStates, BroadcastStates,
    MessageStates, GroupSettingsStates, ConfirmUserStates,
    SubjectManagementStates, ScheduleManagementStates, StudentManagementStates,
    GradeInputStates, AttendanceStates, AddStudentStates
)
from src.keyboards.menus import get_main_menu, get_cancel_keyboard, get_confirm_keyboard
from src.keyboards.inline import (
    get_students_keyboard, get_subject_type_keyboard, get_pending_users_keyboard,
    get_user_confirm_keyboard, get_week_type_inline_keyboard,
    get_subjects_keyboard, get_grade_types_keyboard,
    get_attend_buttons_keyboard, get_attendance_date_keyboard, get_attendance_lessons_keyboard
)
from src.handlers.filters import curator_filter, curator_callback_filter

router = Router()

GRADE_MAX_SCORES = {
    "kr1": 20, "m1": 30, "kr2": 20, "m2": 30,
    "exam": 100, "pass_mid": 40, "pass_final": 60,
}


# ============== ЖУРНАЛ ГРУПИ ==============

@router.message(F.text == "📊 Журнал групи", curator_filter)
async def show_group_journal(message: Message):
    """Показати журнал групи у вигляді таблиці"""
    from src.database.queries import get_student_absences_count, get_conducted_lessons_count

    user = await get_user(message.from_user.id)
    group = await get_group(user.group_id)
    students = await get_students_by_group(user.group_id)
    subjects = await get_subjects_by_group(user.group_id)

    if not students:
        await message.answer("У групі ще немає студентів")
        return

    if not subjects:
        await message.answer("Предмети ще не додано")
        return

    # Формуємо таблицю оцінок
    lines = [f"📊 Журнал групи {group.name}\n"]

    # Скорочені назви предметів (перші 8 символів)
    subj_names = [s.name[:8] for s in subjects]

    # Заголовок таблиці
    header = "Студент".ljust(20) + " │ " + " │ ".join(n.center(8) for n in subj_names) + " │ Пр%"
    separator = "─" * len(header)

    lines.append(f"```")
    lines.append(separator)
    lines.append(header)
    lines.append(separator)

    # Дані студентів
    for student in students:
        # Скорочуємо ПІБ до 20 символів
        name = student.full_name
        if len(name) > 20:
            parts = name.split()
            if len(parts) >= 2:
                name = f"{parts[0]} {parts[1][0]}."
            else:
                name = name[:18] + ".."
        name = name.ljust(20)

        grades = []
        for subject in subjects:
            rating = await GradeService.calculate_semester_rating(
                student.telegram_id, subject.id
            )
            if rating > 0:
                grades.append(str(rating).center(8))
            else:
                grades.append("—".center(8))

        # Загальний % пропусків
        total_absences = 0
        total_conducted = 0
        for subject in subjects:
            absences = await get_student_absences_count(student.telegram_id, subject.id)
            conducted = await get_conducted_lessons_count(user.group_id, subject.id)
            total_absences += absences
            total_conducted += conducted

        if total_conducted > 0:
            absence_pct = round((total_absences / total_conducted) * 100)
            if absence_pct >= 30:
                pct_str = f"{absence_pct}%!"
            elif absence_pct >= 20:
                pct_str = f"{absence_pct}%"
            else:
                pct_str = f"{absence_pct}%"
        else:
            pct_str = "—"

        row = name + " │ " + " │ ".join(grades) + " │ " + pct_str.rjust(3)
        lines.append(row)

    lines.append(separator)
    lines.append("```")

    # Легенда
    lines.append("\n📝 Оцінки = сума балів за семестр")
    lines.append("📋 Пр% = відсоток пропусків")
    lines.append("\n💡 Для Excel-файлу: 📥 Експорт журналу")

    await message.answer("\n".join(lines), parse_mode="Markdown")


# ============== ЗВІТ ==============

@router.message(F.text == "📈 Звіт", curator_filter)
async def generate_report(message: Message):
    """Згенерувати звіт по групі"""
    user = await get_user(message.from_user.id)

    notifier = NotificationService(message.bot)
    report = await notifier.generate_weekly_report(user.group_id)

    await message.answer(report)


# ============== ЕКСПОРТ ЖУРНАЛУ ==============

@router.message(F.text == "📥 Експорт журналу", curator_filter)
async def export_journal(message: Message):
    """Експортувати журнал групи в Excel"""
    from aiogram.types import BufferedInputFile

    user = await get_user(message.from_user.id)
    group = await get_group(user.group_id)
    students = await get_students_by_group(user.group_id)
    subjects = await get_subjects_by_group(user.group_id)

    if not students:
        await message.answer("У групі ще немає студентів")
        return

    if not subjects:
        await message.answer("Предмети ще не додано")
        return

    await message.answer("⏳ Формую файл журналу...")

    try:
        # Генеруємо Excel-файл
        excel_data = await export_grades_journal(user.group_id)

        # Формуємо назву файлу
        filename = f"Журнал_{group.name}_{date.today().strftime('%d_%m_%Y')}.xlsx"

        # Відправляємо файл
        document = BufferedInputFile(
            file=excel_data.read(),
            filename=filename
        )

        await message.answer_document(
            document,
            caption=(
                f"📥 Журнал групи {group.name}\n\n"
                f"📊 Студентів: {len(students)}\n"
                f"📚 Предметів: {len(subjects)}\n\n"
                f"Файл містить:\n"
                f"• Оцінки (з кольоровим виділенням)\n"
                f"• Відвідуваність\n"
                f"• Зведену таблицю успішності\n\n"
                f"Відкрийте в Excel та друкуйте!"
            )
        )
    except Exception as e:
        await message.answer(
            f"❌ Помилка при формуванні файлу: {str(e)}\n\n"
            f"Переконайтесь, що встановлено openpyxl:\n"
            f"`pip install openpyxl`"
        )


# ============== РОЗСИЛКА ==============

@router.message(F.text == "📢 Розсилка", curator_filter)
async def start_broadcast(message: Message, state: FSMContext):
    """Почати розсилку повідомлення групі"""
    await message.answer(
        "📢 Розсилка повідомлення всій групі\n\n"
        "Введіть текст повідомлення:",
        reply_markup=get_cancel_keyboard()
    )
    await state.set_state(BroadcastStates.input_message)


@router.message(BroadcastStates.input_message)
async def input_broadcast_message(message: Message, state: FSMContext):
    """Введення тексту розсилки"""
    user = await get_user(message.from_user.id)

    if message.text == "❌ Скасувати":
        await state.clear()
        await message.answer("Скасовано", reply_markup=get_main_menu(user.role))
        return

    await state.update_data(broadcast_text=message.text)

    students = await get_students_by_group(user.group_id)

    await message.answer(
        f"📢 Повідомлення буде надіслано {len(students)} студентам:\n\n"
        f"«{message.text}»\n\n"
        f"Підтвердити?",
        reply_markup=get_confirm_keyboard()
    )
    await state.set_state(BroadcastStates.confirm_broadcast)


@router.message(BroadcastStates.confirm_broadcast)
async def confirm_broadcast(message: Message, state: FSMContext):
    """Підтвердження розсилки"""
    user = await get_user(message.from_user.id)

    if message.text == "❌ Скасувати":
        await state.clear()
        await message.answer("Скасовано", reply_markup=get_main_menu(user.role))
        return

    if message.text != "✅ Підтвердити":
        await message.answer("Натисніть кнопку")
        return

    from src.services.messaging import MessagingService

    data = await state.get_data()
    students = await get_students_by_group(user.group_id)
    group = await get_group(user.group_id)

    broadcast_text = f"📢 Повідомлення від куратора:\n\n{data['broadcast_text']}"

    sent, failed_names = await MessagingService.send_broadcast(
        bot=message.bot,
        sender_id=user.telegram_id,
        sender_role=user.role,
        group_id=user.group_id,
        recipients=students,
        text=broadcast_text
    )

    await state.clear()

    result_text = f"✅ Повідомлення надіслано {sent}/{len(students)} студентам"
    if failed_names:
        result_text += f"\n\n⚠️ Не доставлено ({len(failed_names)}):\n"
        result_text += "\n".join(f"• {name}" for name in failed_names[:10])
        if len(failed_names) > 10:
            result_text += f"\n...та ще {len(failed_names) - 10}"

    await message.answer(result_text, reply_markup=get_main_menu(user.role))


# ============== НАПИСАТИ СТУДЕНТУ ==============

@router.message(F.text == "✉️ Написати студенту", curator_filter)
async def start_dm_to_student(message: Message, state: FSMContext):
    """Почати особисте повідомлення студенту"""
    user = await get_user(message.from_user.id)
    all_students = await get_students_by_group(user.group_id)
    students = [s for s in all_students if s.telegram_id > 0]

    if not students:
        await message.answer("У групі немає студентів")
        return

    await message.answer(
        "✉️ Оберіть студента:",
        reply_markup=get_students_keyboard(students, "dm_student")
    )
    await state.set_state(MessageStates.select_student)


@router.callback_query(F.data.startswith("dm_student:"), curator_callback_filter)
async def select_dm_student(callback: CallbackQuery, state: FSMContext):
    """Вибір студента для особистого повідомлення"""
    student_id = int(callback.data.split(":")[1])
    student = await get_user(student_id)

    await state.update_data(student_id=student_id, student_name=student.full_name)

    await callback.message.edit_text(
        f"✉️ Повідомлення для {student.full_name}\n\n"
        f"Введіть текст:"
    )
    await state.set_state(MessageStates.input_dm_message)


@router.message(MessageStates.input_dm_message)
async def input_dm_message(message: Message, state: FSMContext):
    """Введення тексту особистого повідомлення"""
    user = await get_user(message.from_user.id)

    if message.text == "❌ Скасувати":
        await state.clear()
        await message.answer("Скасовано", reply_markup=get_main_menu(user.role))
        return

    from src.services.messaging import MessagingService

    data = await state.get_data()

    success = await MessagingService.send_to_user(
        bot=message.bot,
        recipient_id=data["student_id"],
        text=f"✉️ Особисте повідомлення від куратора:\n\n{message.text}",
        sender_id=user.telegram_id,
        sender_role=user.role,
        group_id=user.group_id
    )

    await state.clear()

    if success:
        await message.answer(
            f"✅ Повідомлення надіслано {data['student_name']}",
            reply_markup=get_main_menu(user.role)
        )
    else:
        await message.answer(
            f"⚠️ Повідомлення збережено, але не доставлено в реальному часі.\n"
            f"Студент {data['student_name']} побачить його у «📨 Вхідні».",
            reply_markup=get_main_menu(user.role)
        )


# ============== ПРЕДМЕТИ (додавання) ==============

@router.message(SubjectInputStates.input_name)
async def input_subject_name(message: Message, state: FSMContext):
    """Введення назви предмету"""
    user = await get_user(message.from_user.id)

    if message.text == "❌ Скасувати":
        await state.clear()
        await message.answer("Скасовано", reply_markup=get_main_menu(user.role))
        return

    await state.update_data(subject_name=message.text.strip())

    await message.answer(
        f"📚 Предмет: {message.text}\n\nОберіть тип:",
        reply_markup=get_subject_type_keyboard()
    )
    await state.set_state(SubjectInputStates.select_type)


@router.callback_query(F.data.startswith("subject_type:"), curator_callback_filter)
async def select_subject_type(callback: CallbackQuery, state: FSMContext):
    """Вибір типу предмету — зберігаємо одразу, дати розраховуються автоматично"""
    from src.services.schedule import ScheduleService

    type_str = callback.data.split(":")[1]
    subject_type = SubjectType.RATED if type_str == "rated" else SubjectType.PASS

    data = await state.get_data()
    user = await get_user(callback.from_user.id)
    group = await get_group(user.group_id)

    # Розрахунок дат автоматично на основі семестру
    dates = ScheduleService.calculate_deadline_dates(
        group.semester_start_date,
        subject_type
    )

    await create_subject(
        group_id=user.group_id,
        name=data["subject_name"],
        subject_type=subject_type,
        **dates
    )

    await state.clear()
    type_name = "рейтинговий" if subject_type == SubjectType.RATED else "заліковий"
    await callback.message.edit_text(
        f"✅ Предмет «{data['subject_name']}» ({type_name}) додано\n\n"
        f"Дедлайни розраховано автоматично на основі дати початку семестру."
    )
    await callback.message.answer("Головне меню:", reply_markup=get_main_menu(user.role))


async def parse_date(text: str) -> date | None:
    """Парсинг дати з тексту"""
    if text.lower() in ("пропустити", "skip", "-"):
        return None
    try:
        parts = text.split(".")
        return date(int(parts[2]), int(parts[1]), int(parts[0]))
    except (ValueError, IndexError):
        return None


# ============== НАЛАШТУВАННЯ ==============

@router.message(F.text == "⚙️ Налаштування", curator_filter)
async def show_settings(message: Message, state: FSMContext):
    """Показати налаштування групи"""
    user = await get_user(message.from_user.id)
    group = await get_group(user.group_id)

    semester_start = group.semester_start_date.strftime("%d.%m.%Y") if group.semester_start_date else "не встановлено"
    week_parity = "Чисельник" if group.week_parity_at_start == WeekType.NUMERATOR else "Знаменник"

    await message.answer(
        f"⚙️ Налаштування групи {group.name}\n\n"
        f"📅 Початок семестру: {semester_start}\n"
        f"📆 Перший тиждень: {week_parity}\n\n"
        f"Введіть нову дату початку семестру (ДД.ММ.РРРР)\n"
        f"або 'пропустити' щоб залишити поточну:",
        reply_markup=get_cancel_keyboard()
    )
    await state.set_state(GroupSettingsStates.input_semester_start)


@router.message(GroupSettingsStates.input_semester_start)
async def input_semester_start(message: Message, state: FSMContext):
    """Введення дати початку семестру"""
    user = await get_user(message.from_user.id)

    if message.text == "❌ Скасувати":
        await state.clear()
        await message.answer("Скасовано", reply_markup=get_main_menu(user.role))
        return

    if message.text.lower() not in ("пропустити", "skip", "-"):
        dt = await parse_date(message.text)
        if dt:
            await update_group_settings(user.group_id, semester_start=dt)

    await message.answer(
        "📆 Оберіть тип першого тижня семестру:",
        reply_markup=get_week_type_inline_keyboard()
    )
    await state.set_state(GroupSettingsStates.select_week_parity)


@router.callback_query(F.data.startswith("week_type:"), curator_callback_filter)
async def select_week_parity(callback: CallbackQuery, state: FSMContext):
    """Вибір типу першого тижня"""
    current_state = await state.get_state()
    if current_state != GroupSettingsStates.select_week_parity.state:
        return

    week_type_str = callback.data.split(":")[1]
    week_type = WeekType.NUMERATOR if week_type_str == "numerator" else WeekType.DENOMINATOR

    user = await get_user(callback.from_user.id)
    await update_group_settings(user.group_id, week_parity=week_type)

    await state.clear()
    await callback.message.edit_text("✅ Налаштування збережено")
    await callback.message.answer("Головне меню:", reply_markup=get_main_menu(user.role))


# ============== ПІДТВЕРДЖЕННЯ РЕЄСТРАЦІЙ ==============

@router.message(F.text.in_(["✅ Підтвердити реєстрації", "✅ Заявки"]), curator_filter)
async def show_pending_users(message: Message, state: FSMContext):
    """Показати непідтверджених користувачів"""
    user = await get_user(message.from_user.id)
    pending = await get_pending_users(user.group_id)

    # Фільтруємо непідтверджених
    pending = [u for u in pending if not u.is_confirmed]

    if not pending:
        await message.answer("Немає заявок на реєстрацію")
        return

    await message.answer(
        f"📥 Заявки на реєстрацію ({len(pending)}):\n\n"
        f"Оберіть користувача для підтвердження:",
        reply_markup=get_pending_users_keyboard(pending)
    )


@router.callback_query(F.data.startswith("confirm_user:"), curator_callback_filter)
async def show_user_confirm_dialog(callback: CallbackQuery, state: FSMContext):
    """Показати діалог підтвердження користувача"""
    user_id = int(callback.data.split(":")[1])
    pending_user = await get_user(user_id)

    if not pending_user:
        await callback.answer("Користувача не знайдено")
        return

    await callback.message.edit_text(
        f"👤 {pending_user.full_name}\n\n"
        f"Підтвердити реєстрацію?",
        reply_markup=get_user_confirm_keyboard(user_id)
    )


@router.callback_query(F.data.startswith("approve_user:"), curator_callback_filter)
async def approve_user(callback: CallbackQuery):
    """Підтвердити реєстрацію користувача"""
    user_id = int(callback.data.split(":")[1])
    pending_user = await get_user(user_id)

    if not pending_user:
        await callback.answer("Користувача не знайдено")
        return

    await confirm_user(user_id)

    # Сповіщаємо користувача
    try:
        await callback.bot.send_message(
            user_id,
            "✅ Вашу реєстрацію підтверджено!\n\n"
            "Тепер ви можете користуватися ботом. Натисніть /start"
        )
    except Exception:
        pass

    await callback.message.edit_text(f"✅ {pending_user.full_name} підтверджено")

    # Показуємо решту заявок
    curator = await get_user(callback.from_user.id)
    pending = await get_pending_users(curator.group_id)
    pending = [u for u in pending if not u.is_confirmed]

    if pending:
        await callback.message.answer(
            f"Залишилось заявок: {len(pending)}",
            reply_markup=get_pending_users_keyboard(pending)
        )


@router.callback_query(F.data.startswith("reject_user:"), curator_callback_filter)
async def reject_user(callback: CallbackQuery):
    """Відхилити реєстрацію користувача"""
    user_id = int(callback.data.split(":")[1])
    pending_user = await get_user(user_id)

    if not pending_user:
        await callback.answer("Користувача не знайдено")
        return

    # Видаляємо користувача
    from src.database.connection import get_db
    db = await get_db()
    await db.execute("DELETE FROM users WHERE telegram_id = ?", (user_id,))
    await db.commit()

    # Сповіщаємо користувача
    try:
        await callback.bot.send_message(
            user_id,
            "❌ Вашу заявку на реєстрацію відхилено.\n"
            "Зверніться до куратора для уточнення."
        )
    except Exception:
        pass

    await callback.message.edit_text(f"❌ Заявку {pending_user.full_name} відхилено")


# ============== УПРАВЛІННЯ СТУДЕНТАМИ ==============

@router.message(F.text == "👥 Студенти", curator_filter)
async def show_students_management(message: Message, state: FSMContext):
    """Показати список студентів для управління"""
    from src.keyboards.inline import get_students_manage_keyboard

    user = await get_user(message.from_user.id)
    students = await get_students_by_group(user.group_id)

    if not students:
        await message.answer("У групі немає студентів")
        return

    await message.answer(
        "👥 Управління студентами\n\n"
        "Оберіть студента для перегляду профілю:",
        reply_markup=get_students_manage_keyboard(students)
    )


@router.callback_query(F.data == "students_expelled", curator_callback_filter)
async def show_expelled_students(callback: CallbackQuery):
    """Показати відрахованих студентів"""
    from src.database.queries import get_expelled_users
    from src.keyboards.inline import get_students_manage_keyboard

    user = await get_user(callback.from_user.id)
    expelled = await get_expelled_users(user.group_id)

    if not expelled:
        await callback.answer("Немає відрахованих студентів")
        return

    await callback.message.edit_text(
        "🚫 Відраховані студенти\n\n"
        "Оберіть для перегляду профілю:",
        reply_markup=get_students_manage_keyboard(expelled, show_expelled=True)
    )


@router.callback_query(F.data == "students_active", curator_callback_filter)
async def show_active_students(callback: CallbackQuery):
    """Показати активних студентів"""
    from src.keyboards.inline import get_students_manage_keyboard

    user = await get_user(callback.from_user.id)
    students = await get_students_by_group(user.group_id)

    await callback.message.edit_text(
        "👥 Управління студентами\n\n"
        "Оберіть студента для перегляду профілю:",
        reply_markup=get_students_manage_keyboard(students)
    )


@router.callback_query(F.data.startswith("student_profile:"), curator_callback_filter)
async def show_student_profile(callback: CallbackQuery):
    """Показати профіль студента"""
    from src.keyboards.inline import get_student_profile_keyboard
    from src.database.queries import get_student_absences_count, get_conducted_lessons_count

    student_id = int(callback.data.split(":")[1])
    student = await get_user(student_id)
    user = await get_user(callback.from_user.id)

    if not student:
        await callback.answer("Студента не знайдено")
        return

    # Статистика
    subjects = await get_subjects_by_group(user.group_id)
    total_rating = 0
    count = 0
    total_absences = 0
    total_conducted = 0

    for subject in subjects:
        rating = await GradeService.calculate_semester_rating(student_id, subject.id)
        if rating > 0:
            total_rating += rating
            count += 1
        absences = await get_student_absences_count(student_id, subject.id)
        conducted = await get_conducted_lessons_count(user.group_id, subject.id)
        total_absences += absences
        total_conducted += conducted

    avg_rating = total_rating / count if count > 0 else 0
    absence_pct = (total_absences / total_conducted * 100) if total_conducted > 0 else 0

    is_preregistered = student.telegram_id < 0
    role_name = "Студент"

    if student.is_expelled:
        status = "🚫 Відрахований"
    else:
        status = "✅ Активний"
    id_display = "—" if is_preregistered else str(student.telegram_id)

    text = (
        f"👤 *Профіль студента*\n\n"
        f"*ПІБ:* {student.full_name}\n"
        f"*Статус:* {status}\n"
        f"*ID:* `{student.telegram_id}`\n\n"
        f"📊 *Статистика:*\n"
        f"Середній бал: {avg_rating:.1f}\n"
        f"Пропуски: {absence_pct:.1f}%"
    )

    await callback.message.edit_text(
        text,
        reply_markup=get_student_profile_keyboard(student_id, student.is_expelled, is_preregistered),
        parse_mode="Markdown"
    )


@router.callback_query(F.data.startswith("student_edit_name:"), curator_callback_filter)
async def start_edit_student_name(callback: CallbackQuery, state: FSMContext):
    """Почати редагування ПІБ студента"""
    from src.states.fsm import StudentManagementStates

    student_id = int(callback.data.split(":")[1])
    student = await get_user(student_id)

    await state.update_data(editing_student_id=student_id)
    await state.set_state(StudentManagementStates.edit_name)

    await callback.message.edit_text(
        f"✏️ Редагування ПІБ\n\n"
        f"Поточне: {student.full_name}\n\n"
        f"Введіть нове ПІБ:"
    )


@router.message(StudentManagementStates.edit_name, F.text)
async def process_student_name_edit(message: Message, state: FSMContext):
    """Обробка нового ПІБ студента"""
    from src.database.queries import update_user_name

    data = await state.get_data()
    student_id = data.get("editing_student_id")

    if not student_id:
        await state.clear()
        return

    new_name = message.text.strip()
    if len(new_name) < 3:
        await message.answer("❌ Занадто коротке ім'я. Введіть повне ПІБ:")
        return

    await update_user_name(student_id, new_name)
    await state.clear()

    user = await get_user(message.from_user.id)
    await message.answer(
        f"✅ ПІБ змінено на: {new_name}",
        reply_markup=get_main_menu(user.role)
    )


@router.callback_query(F.data.startswith("student_expel:"), curator_callback_filter)
async def confirm_expel_student(callback: CallbackQuery):
    """Підтвердження відрахування"""
    from src.keyboards.inline import get_confirm_inline_keyboard

    student_id = int(callback.data.split(":")[1])
    student = await get_user(student_id)

    await callback.message.edit_text(
        f"🚫 Відрахувати студента?\n\n"
        f"*{student.full_name}*\n\n"
        f"Студент буде заблокований, але його дані збережуться.",
        reply_markup=get_confirm_inline_keyboard(
            f"student_expel_confirm:{student_id}",
            "student_back"
        ),
        parse_mode="Markdown"
    )


@router.callback_query(F.data.startswith("student_expel_confirm:"), curator_callback_filter)
async def expel_student(callback: CallbackQuery):
    """Відрахувати студента"""
    from src.database.queries import expel_user

    student_id = int(callback.data.split(":")[1])
    student = await get_user(student_id)

    await expel_user(student_id)

    # Сповіщаємо студента
    try:
        await callback.bot.send_message(
            student_id,
            "🚫 Вас відраховано з групи.\n"
            "Для уточнень зверніться до куратора."
        )
    except Exception:
        pass

    user = await get_user(callback.from_user.id)
    await callback.message.edit_text(f"🚫 {student.full_name} відраховано")
    await callback.message.answer("Головне меню:", reply_markup=get_main_menu(user.role))


@router.callback_query(F.data.startswith("student_reinstate:"), curator_callback_filter)
async def reinstate_student(callback: CallbackQuery):
    """Поновити студента"""
    from src.database.queries import reinstate_user

    student_id = int(callback.data.split(":")[1])
    student = await get_user(student_id)

    await reinstate_user(student_id)

    # Сповіщаємо студента
    try:
        await callback.bot.send_message(
            student_id,
            "🔄 Вас поновлено в групі!\n"
            "Натисніть /start для продовження роботи."
        )
    except Exception:
        pass

    user = await get_user(callback.from_user.id)
    await callback.message.edit_text(f"🔄 {student.full_name} поновлено")
    await callback.message.answer("Головне меню:", reply_markup=get_main_menu(user.role))


@router.callback_query(F.data == "student_back", curator_callback_filter)
async def back_to_students(callback: CallbackQuery, state: FSMContext):
    """Повернутися до списку студентів"""
    from src.keyboards.inline import get_students_manage_keyboard

    await state.clear()
    user = await get_user(callback.from_user.id)
    students = await get_students_by_group(user.group_id)

    await callback.message.edit_text(
        "👥 Управління студентами\n\n"
        "Оберіть студента для перегляду профілю:",
        reply_markup=get_students_manage_keyboard(students)
    )


# ============== УПРАВЛІННЯ ПРЕДМЕТАМИ (CRUD) ==============

@router.message(F.text == "📚 Предмети", curator_filter)
async def show_subjects_management(message: Message, state: FSMContext):
    """Показати список предметів для управління"""
    from src.keyboards.inline import get_subjects_list_keyboard

    await state.clear()
    user = await get_user(message.from_user.id)
    subjects = await get_subjects_by_group(user.group_id)

    await message.answer(
        "📚 Управління предметами\n\n"
        "Оберіть предмет для редагування або додайте новий:",
        reply_markup=get_subjects_list_keyboard(subjects)
    )


@router.callback_query(F.data.startswith("subj_manage:"), curator_callback_filter)
async def show_subject_management(callback: CallbackQuery):
    """Показати управління предметом"""
    from src.database.queries import get_subject, has_grades
    from src.keyboards.inline import get_subject_manage_keyboard

    subject_id = int(callback.data.split(":")[1])
    subject = await get_subject(subject_id)
    has_grades_flag = await has_grades(subject_id)

    type_name = "Рейтинговий" if subject.type.value == "rated" else "Заліковий"

    # Формуємо інфо про дати
    dates_info = ""
    if subject.type.value == "rated":
        dates_info = (
            f"КР1: {subject.kr1_date.strftime('%d.%m') if subject.kr1_date else '—'}\n"
            f"М1: {subject.m1_date.strftime('%d.%m') if subject.m1_date else '—'}\n"
            f"КР2: {subject.kr2_date.strftime('%d.%m') if subject.kr2_date else '—'}\n"
            f"М2: {subject.m2_date.strftime('%d.%m') if subject.m2_date else '—'}"
        )
    else:
        dates_info = (
            f"Проміжна: {subject.pass_mid_date.strftime('%d.%m') if subject.pass_mid_date else '—'}\n"
            f"Підсумкова: {subject.pass_final_date.strftime('%d.%m') if subject.pass_final_date else '—'}"
        )

    text = (
        f"📚 *{subject.name}*\n\n"
        f"Тип: {type_name}\n"
        f"{dates_info}\n\n"
        f"{'⚠️ Є оцінки — видалення видалить і їх!' if has_grades_flag else ''}"
    )

    await callback.message.edit_text(
        text,
        reply_markup=get_subject_manage_keyboard(subject_id, has_grades_flag),
        parse_mode="Markdown"
    )


@router.callback_query(F.data == "subj_add", curator_callback_filter)
async def start_add_subject(callback: CallbackQuery, state: FSMContext):
    """Почати додавання предмету"""
    await callback.message.edit_text(
        "📚 Додавання предмету\n\n"
        "Введіть назву нового предмету:"
    )
    await state.set_state(SubjectInputStates.input_name)


@router.callback_query(F.data.startswith("subj_edit_name:"), curator_callback_filter)
async def start_edit_subject_name(callback: CallbackQuery, state: FSMContext):
    """Почати редагування назви предмету"""
    from src.states.fsm import SubjectManagementStates
    from src.database.queries import get_subject

    subject_id = int(callback.data.split(":")[1])
    subject = await get_subject(subject_id)

    await state.update_data(editing_subject_id=subject_id)
    await state.set_state(SubjectManagementStates.edit_name)

    await callback.message.edit_text(
        f"✏️ Редагування назви\n\n"
        f"Поточна: {subject.name}\n\n"
        f"Введіть нову назву:"
    )


@router.message(SubjectManagementStates.edit_name, F.text)
async def process_subject_name_edit(message: Message, state: FSMContext):
    """Обробка нової назви предмету"""
    from src.database.queries import update_subject

    data = await state.get_data()
    subject_id = data.get("editing_subject_id")

    if not subject_id:
        await state.clear()
        return

    new_name = message.text.strip()
    if len(new_name) < 2:
        await message.answer("❌ Занадто коротка назва:")
        return

    await update_subject(subject_id, name=new_name)
    await state.clear()

    user = await get_user(message.from_user.id)
    await message.answer(
        f"✅ Назву змінено на: {new_name}",
        reply_markup=get_main_menu(user.role)
    )


@router.callback_query(F.data.startswith("subj_delete:"), curator_callback_filter)
async def delete_subject_handler(callback: CallbackQuery):
    """Видалити предмет"""
    from src.database.queries import delete_subject, get_subject

    subject_id = int(callback.data.split(":")[1])
    subject = await get_subject(subject_id)

    await delete_subject(subject_id)

    await callback.message.edit_text(f"🗑 Предмет «{subject.name}» видалено")

    user = await get_user(callback.from_user.id)
    await callback.message.answer("Головне меню:", reply_markup=get_main_menu(user.role))


@router.callback_query(F.data.startswith("subj_delete_force:"), curator_callback_filter)
async def confirm_force_delete_subject(callback: CallbackQuery):
    """Підтвердити видалення предмету з даними"""
    from src.database.queries import get_subject
    from src.keyboards.inline import get_confirm_inline_keyboard

    subject_id = int(callback.data.split(":")[1])
    subject = await get_subject(subject_id)

    await callback.message.edit_text(
        f"⚠️ *Видалити предмет з усіма даними?*\n\n"
        f"Предмет: {subject.name}\n\n"
        f"Буде видалено:\n"
        f"• Усі оцінки\n"
        f"• Відвідуваність\n"
        f"• Розклад\n\n"
        f"Цю дію не можна скасувати!",
        reply_markup=get_confirm_inline_keyboard(
            f"subj_delete_confirm:{subject_id}",
            "subj_back"
        ),
        parse_mode="Markdown"
    )


@router.callback_query(F.data.startswith("subj_delete_confirm:"), curator_callback_filter)
async def force_delete_subject(callback: CallbackQuery):
    """Видалити предмет з усіма даними"""
    from src.database.queries import delete_subject_cascade, get_subject

    subject_id = int(callback.data.split(":")[1])
    subject = await get_subject(subject_id)

    await delete_subject_cascade(subject_id)

    await callback.message.edit_text(f"🗑 Предмет «{subject.name}» та всі пов'язані дані видалено")

    user = await get_user(callback.from_user.id)
    await callback.message.answer("Головне меню:", reply_markup=get_main_menu(user.role))


@router.callback_query(F.data == "subj_back", curator_callback_filter)
async def back_to_subjects(callback: CallbackQuery, state: FSMContext):
    """Повернутися до списку предметів"""
    from src.keyboards.inline import get_subjects_list_keyboard

    await state.clear()
    user = await get_user(callback.from_user.id)
    subjects = await get_subjects_by_group(user.group_id)

    await callback.message.edit_text(
        "📚 Управління предметами\n\n"
        "Оберіть предмет для редагування або додайте новий:",
        reply_markup=get_subjects_list_keyboard(subjects)
    )


# ============== УПРАВЛІННЯ РОЗКЛАДОМ (CRUD) ==============

@router.message(F.text == "📅 Розклад", curator_filter)
async def show_schedule_management(message: Message, state: FSMContext):
    """Показати управління розкладом"""
    from src.keyboards.inline import get_schedule_week_keyboard

    await state.clear()

    await message.answer(
        "📅 Управління розкладом\n\n"
        "Оберіть день для редагування:",
        reply_markup=get_schedule_week_keyboard(),
        parse_mode="Markdown"
    )


@router.callback_query(F.data.startswith("sched_day:"), curator_callback_filter)
async def show_schedule_day(callback: CallbackQuery):
    """Показати розклад на день"""
    from src.keyboards.inline import get_schedule_day_keyboard
    from src.database.queries import get_schedule_for_day
    from src.services.schedule import ScheduleService

    parts = callback.data.split(":")
    day = int(parts[1])

    user = await get_user(callback.from_user.id)
    items = await get_schedule_for_day(user.group_id, ScheduleService.DEFAULT_WEEK_TYPE, day)

    days = ["Понеділок", "Вівторок", "Середа", "Четвер", "П'ятниця", "Субота"]
    day_name = days[day]

    text = f"📅 *{day_name}*\n\n"

    if items:
        for item in sorted(items, key=lambda x: x.lesson_number):
            classroom = f" ({item.classroom})" if item.classroom else ""
            text += f"{item.lesson_number}. {item.subject_name}{classroom}\n"
    else:
        text += "Пар немає"

    await callback.message.edit_text(
        text,
        reply_markup=get_schedule_day_keyboard(items, day),
        parse_mode="Markdown"
    )


@router.callback_query(F.data.startswith("sched_del:"), curator_callback_filter)
async def delete_schedule_item_handler(callback: CallbackQuery):
    """Видалити пару з розкладу"""
    from src.database.queries import delete_schedule_item, get_schedule_item

    item_id = int(callback.data.split(":")[1])
    item = await get_schedule_item(item_id)

    if item:
        await delete_schedule_item(item_id)
        await callback.answer(f"Видалено: {item.subject_name}")

        # Оновлюємо список
        callback.data = f"sched_day:{item.day_of_week}"
        await show_schedule_day(callback)
    else:
        await callback.answer("Пару не знайдено")


@router.callback_query(F.data.startswith("sched_add:"), curator_callback_filter)
async def start_add_schedule_item(callback: CallbackQuery, state: FSMContext):
    """Почати додавання пари"""
    from src.states.fsm import ScheduleManagementStates
    from src.keyboards.inline import get_lessons_keyboard

    parts = callback.data.split(":")
    day = int(parts[1])

    await state.update_data(sched_day=day)

    await callback.message.edit_text(
        "➕ Додавання пари\n\n"
        "Оберіть номер пари:",
        reply_markup=get_lessons_keyboard()
    )
    await state.set_state(ScheduleManagementStates.add_lesson)


@router.callback_query(F.data.startswith("lesson_num:"), curator_callback_filter)
async def select_lesson_number(callback: CallbackQuery, state: FSMContext):
    """Вибір номера пари"""
    from src.states.fsm import ScheduleManagementStates
    from src.keyboards.inline import get_subjects_keyboard

    current_state = await state.get_state()
    if current_state != ScheduleManagementStates.add_lesson.state:
        return

    lesson_num = int(callback.data.split(":")[1])
    await state.update_data(sched_lesson_num=lesson_num)

    user = await get_user(callback.from_user.id)
    subjects = await get_subjects_by_group(user.group_id)

    if not subjects:
        await callback.message.edit_text("❌ Спочатку додайте предмети!")
        await state.clear()
        return

    await callback.message.edit_text(
        f"Пара №{lesson_num}\n\n"
        "Оберіть предмет:",
        reply_markup=get_subjects_keyboard(subjects, "sched_subj")
    )
    await state.set_state(ScheduleManagementStates.select_subject)


@router.callback_query(F.data.startswith("sched_subj:"), curator_callback_filter)
async def select_schedule_subject(callback: CallbackQuery, state: FSMContext):
    """Вибір предмету для розкладу"""
    from src.states.fsm import ScheduleManagementStates
    from src.database.queries import get_subject

    current_state = await state.get_state()
    if current_state != ScheduleManagementStates.select_subject.state:
        return

    subject_id = int(callback.data.split(":")[1])
    subject = await get_subject(subject_id)

    await state.update_data(sched_subject_id=subject_id, sched_subject_name=subject.name)

    await callback.message.edit_text(
        f"Предмет: {subject.name}\n\n"
        "Введіть номер аудиторії (або '-' щоб пропустити):"
    )
    await state.set_state(ScheduleManagementStates.input_classroom)


@router.message(ScheduleManagementStates.input_classroom, F.text)
async def input_classroom(message: Message, state: FSMContext):
    """Введення аудиторії"""
    from src.database.queries import add_schedule_item
    from src.services.schedule import ScheduleService

    data = await state.get_data()
    classroom = message.text.strip() if message.text.strip() != "-" else None

    user = await get_user(message.from_user.id)

    await add_schedule_item(
        group_id=user.group_id,
        week_type=ScheduleService.DEFAULT_WEEK_TYPE,
        day_of_week=data["sched_day"],
        lesson_number=data["sched_lesson_num"],
        subject_id=data["sched_subject_id"],
        classroom=classroom
    )

    await state.clear()
    await message.answer(
        f"✅ Додано: {data['sched_subject_name']}" + (f" ({classroom})" if classroom else ""),
        reply_markup=get_main_menu(user.role)
    )


@router.callback_query(F.data == "sched_back", curator_callback_filter)
async def back_to_schedule_week(callback: CallbackQuery, state: FSMContext):
    """Повернутися до вибору дня"""
    from src.keyboards.inline import get_schedule_week_keyboard

    await state.clear()

    await callback.message.edit_text(
        "📅 Управління розкладом\n\n"
        "Оберіть день для редагування:",
        reply_markup=get_schedule_week_keyboard(),
        parse_mode="Markdown"
    )


@router.callback_query(F.data == "sched_back_main", curator_callback_filter)
async def back_to_main_from_schedule(callback: CallbackQuery, state: FSMContext):
    """Повернутися в головне меню"""
    await state.clear()
    user = await get_user(callback.from_user.id)
    await callback.message.edit_text("Головне меню")
    await callback.message.answer(":", reply_markup=get_main_menu(user.role))


# ============== ВИСТАВЛЕННЯ ОЦІНОК ==============

@router.message(F.text == "✏️ Оцінки", curator_filter)
async def start_grade_input(message: Message, state: FSMContext):
    """Почати виставлення оцінки"""
    user = await get_user(message.from_user.id)
    subjects = await get_subjects_by_group(user.group_id)

    if not subjects:
        await message.answer("Предмети ще не додано")
        return

    await message.answer(
        "✏️ Виставлення оцінки\n\nОберіть предмет:",
        reply_markup=get_subjects_keyboard(subjects, "grade_subj")
    )
    await state.set_state(GradeInputStates.select_subject)


@router.callback_query(GradeInputStates.select_subject, F.data.startswith("grade_subj:"), curator_callback_filter)
async def select_grade_subject(callback: CallbackQuery, state: FSMContext):
    """Вибір предмету для оцінки"""
    from src.database.queries import get_subject

    subject_id = int(callback.data.split(":")[1])
    subject = await get_subject(subject_id)

    await state.update_data(
        grade_subject_id=subject_id,
        grade_subject_type=subject.type.value,
        grade_subject_name=subject.name
    )

    await callback.message.edit_text(
        f"📚 Предмет: {subject.name}\n\nОберіть тип оцінки:",
        reply_markup=get_grade_types_keyboard(subject.type, "grade_type")
    )
    await state.set_state(GradeInputStates.select_grade_type)


@router.callback_query(GradeInputStates.select_grade_type, F.data.startswith("grade_type:"), curator_callback_filter)
async def select_grade_type_for_input(callback: CallbackQuery, state: FSMContext):
    """Вибір типу оцінки"""
    grade_type_str = callback.data.split(":")[1]
    max_score = GRADE_MAX_SCORES.get(grade_type_str, 100)

    data = await state.get_data()
    await state.update_data(grade_type=grade_type_str, grade_max_score=max_score)

    user = await get_user(callback.from_user.id)
    students = await get_students_by_group(user.group_id)

    if not students:
        await callback.message.edit_text("У групі немає студентів")
        await state.clear()
        return

    grade_labels = {
        "kr1": "КР1", "m1": "Модуль 1", "kr2": "КР2",
        "m2": "Модуль 2", "exam": "Екзамен",
        "pass_mid": "Проміжна КР", "pass_final": "Підсумкова КР",
    }
    type_label = grade_labels.get(grade_type_str, grade_type_str.upper())

    await callback.message.edit_text(
        f"📚 {data['grade_subject_name']}\n"
        f"Тип: {type_label} (макс. {max_score} балів)\n\n"
        f"Оберіть студента:",
        reply_markup=get_students_keyboard(students, "grade_student")
    )
    await state.set_state(GradeInputStates.select_student)


@router.callback_query(GradeInputStates.select_student, F.data.startswith("grade_student:"), curator_callback_filter)
async def select_grade_student(callback: CallbackQuery, state: FSMContext):
    """Вибір студента для оцінки"""
    student_id = int(callback.data.split(":")[1])
    student = await get_user(student_id)

    data = await state.get_data()
    await state.update_data(grade_student_id=student_id, grade_student_name=student.full_name)

    grade_labels = {
        "kr1": "КР1", "m1": "Модуль 1", "kr2": "КР2",
        "m2": "Модуль 2", "exam": "Екзамен",
        "pass_mid": "Проміжна КР", "pass_final": "Підсумкова КР",
    }
    type_label = grade_labels.get(data["grade_type"], data["grade_type"].upper())

    await callback.message.edit_text(
        f"👤 {student.full_name}\n"
        f"📚 {data['grade_subject_name']} — {type_label}\n"
        f"Максимум: {data['grade_max_score']} балів\n\n"
        f"Введіть кількість балів (0–{data['grade_max_score']}):"
    )
    await state.set_state(GradeInputStates.input_score)


@router.message(GradeInputStates.input_score, F.text, curator_filter)
async def process_grade_score(message: Message, state: FSMContext):
    """Введення балу"""
    user = await get_user(message.from_user.id)
    data = await state.get_data()

    if message.text == "❌ Скасувати":
        await state.clear()
        await message.answer("Скасовано", reply_markup=get_main_menu(user.role))
        return

    try:
        score = int(message.text.strip())
    except ValueError:
        await message.answer(f"❌ Введіть число від 0 до {data['grade_max_score']}:")
        return

    if score < 0 or score > data["grade_max_score"]:
        await message.answer(f"❌ Бал має бути від 0 до {data['grade_max_score']}:")
        return

    await set_grade(
        student_id=data["grade_student_id"],
        subject_id=data["grade_subject_id"],
        grade_type=GradeType(data["grade_type"]),
        score=score,
        recorded_by=user.telegram_id
    )

    grade_labels = {
        "kr1": "КР1", "m1": "Модуль 1", "kr2": "КР2",
        "m2": "Модуль 2", "exam": "Екзамен",
        "pass_mid": "Проміжна КР", "pass_final": "Підсумкова КР",
    }
    type_label = grade_labels.get(data["grade_type"], data["grade_type"].upper())

    await state.clear()
    await message.answer(
        f"✅ Оцінку збережено!\n\n"
        f"👤 {data['grade_student_name']}\n"
        f"📚 {data['grade_subject_name']}\n"
        f"Тип: {type_label}\n"
        f"Бал: {score}/{data['grade_max_score']}",
        reply_markup=get_main_menu(user.role)
    )


# ============== ВІДВІДУВАНІСТЬ ==============

@router.message(F.text == "📋 Відвідуваність", curator_filter)
async def start_attendance_input(message: Message, state: FSMContext):
    """Почати фіксацію відвідуваності"""
    await message.answer(
        "📋 Фіксація відвідуваності\n\nОберіть дату:",
        reply_markup=get_attendance_date_keyboard()
    )
    await state.set_state(AttendanceStates.select_date)


@router.callback_query(AttendanceStates.select_date, F.data.startswith("att_date:"), curator_callback_filter)
async def select_attendance_date_callback(callback: CallbackQuery, state: FSMContext):
    """Вибір дати через inline кнопку"""
    date_type = callback.data.split(":")[1]

    if date_type == "today":
        from datetime import date as dt_date
        selected_date = dt_date.today()

        user = await get_user(callback.from_user.id)
        subjects = await get_subjects_by_group(user.group_id)

        if not subjects:
            await callback.message.edit_text("Предмети ще не додано")
            await state.clear()
            return

        await state.update_data(att_date=selected_date.isoformat())
        await callback.message.edit_text(
            f"📅 Дата: {selected_date.strftime('%d.%m.%Y')}\n\nОберіть предмет:",
            reply_markup=get_subjects_keyboard(subjects, "att_subj")
        )
        await state.set_state(AttendanceStates.select_subject)

    elif date_type == "manual":
        await callback.message.edit_text(
            "Введіть дату у форматі ДД.ММ.РРРР:"
        )


@router.message(AttendanceStates.select_date, F.text, curator_filter)
async def input_attendance_date_text(message: Message, state: FSMContext):
    """Введення дати вручну"""
    user = await get_user(message.from_user.id)

    if message.text == "❌ Скасувати":
        await state.clear()
        await message.answer("Скасовано", reply_markup=get_main_menu(user.role))
        return

    parsed = await parse_date(message.text)
    if not parsed:
        await message.answer("❌ Невірний формат. Введіть дату: ДД.ММ.РРРР")
        return

    subjects = await get_subjects_by_group(user.group_id)
    if not subjects:
        await message.answer("Предмети ще не додано")
        await state.clear()
        return

    await state.update_data(att_date=parsed.isoformat())
    await message.answer(
        f"📅 Дата: {parsed.strftime('%d.%m.%Y')}\n\nОберіть предмет:",
        reply_markup=get_subjects_keyboard(subjects, "att_subj")
    )
    await state.set_state(AttendanceStates.select_subject)


@router.callback_query(AttendanceStates.select_subject, F.data.startswith("att_subj:"), curator_callback_filter)
async def select_attendance_subject(callback: CallbackQuery, state: FSMContext):
    """Вибір предмету для відвідуваності"""
    from src.database.queries import get_subject
    from datetime import date as dt_date

    subject_id = int(callback.data.split(":")[1])
    subject = await get_subject(subject_id)

    data = await state.get_data()
    display_date = dt_date.fromisoformat(data["att_date"]).strftime("%d.%m.%Y")

    await state.update_data(att_subject_id=subject_id, att_subject_name=subject.name)

    await callback.message.edit_text(
        f"📅 {display_date} | {subject.name}\n\nОберіть номер пари:",
        reply_markup=get_attendance_lessons_keyboard()
    )
    await state.set_state(AttendanceStates.select_lesson_number)


@router.callback_query(AttendanceStates.select_lesson_number, F.data.startswith("att_lesson:"), curator_callback_filter)
async def select_attendance_lesson(callback: CallbackQuery, state: FSMContext):
    """Вибір номера пари, початок відмітки студентів"""
    from datetime import date as dt_date

    lesson_num = int(callback.data.split(":")[1])
    data = await state.get_data()

    user = await get_user(callback.from_user.id)
    students = await get_students_by_group(user.group_id)

    if not students:
        await callback.message.edit_text("У групі немає студентів")
        await state.clear()
        return

    lesson_date = dt_date.fromisoformat(data["att_date"])
    await record_conducted_lesson(user.group_id, data["att_subject_id"], lesson_date, lesson_num)

    student_ids = [s.telegram_id for s in students]
    await state.update_data(
        att_lesson_num=lesson_num,
        att_student_ids=student_ids,
        att_current_idx=0
    )

    display_date = lesson_date.strftime("%d.%m.%Y")
    first_student = students[0]

    await callback.message.edit_text(
        f"📋 Відвідуваність: {display_date}\n"
        f"📚 {data['att_subject_name']}, пара №{lesson_num}\n\n"
        f"Студент 1/{len(students)}:\n"
        f"👤 {first_student.full_name}",
        reply_markup=get_attend_buttons_keyboard(first_student.telegram_id)
    )
    await state.set_state(AttendanceStates.mark_students)


@router.callback_query(AttendanceStates.mark_students, F.data.startswith("att_mark:"), curator_callback_filter)
async def mark_student_attendance(callback: CallbackQuery, state: FSMContext):
    """Відмітка присутності/відсутності студента"""
    from datetime import date as dt_date

    parts = callback.data.split(":")
    status = parts[1]
    student_id = int(parts[2])

    data = await state.get_data()
    user = await get_user(callback.from_user.id)

    lesson_date = dt_date.fromisoformat(data["att_date"])
    is_present = status == "present"

    await record_attendance(
        student_id=student_id,
        subject_id=data["att_subject_id"],
        lesson_date=lesson_date,
        lesson_number=data["att_lesson_num"],
        is_present=is_present,
        recorded_by=user.telegram_id
    )

    student_ids = data["att_student_ids"]
    next_idx = data["att_current_idx"] + 1

    if next_idx >= len(student_ids):
        await state.clear()
        display_date = lesson_date.strftime("%d.%m.%Y")
        await callback.message.edit_text(
            f"✅ Відвідуваність збережено!\n\n"
            f"📅 {display_date} | {data['att_subject_name']}\n"
            f"Пара №{data['att_lesson_num']}\n"
            f"Відмічено студентів: {len(student_ids)}"
        )
        await callback.message.answer("Головне меню:", reply_markup=get_main_menu(user.role))
    else:
        await state.update_data(att_current_idx=next_idx)
        next_student = await get_user(student_ids[next_idx])
        display_date = lesson_date.strftime("%d.%m.%Y")

        await callback.message.edit_text(
            f"📋 Відвідуваність: {display_date}\n"
            f"📚 {data['att_subject_name']}, пара №{data['att_lesson_num']}\n\n"
            f"Студент {next_idx + 1}/{len(student_ids)}:\n"
            f"👤 {next_student.full_name}",
            reply_markup=get_attend_buttons_keyboard(student_ids[next_idx])
        )


# ============== ДОДАВАННЯ СТУДЕНТА КУРАТОРОМ ==============

@router.callback_query(F.data == "student_add", curator_callback_filter)
async def start_add_student(callback: CallbackQuery, state: FSMContext):
    """Почати додавання студента"""
    await callback.message.edit_text(
        "➕ Додавання студента\n\n"
        "Введіть ПІБ студента (прізвище та ім'я):"
    )
    await state.set_state(AddStudentStates.input_name)


@router.message(AddStudentStates.input_name, F.text)
async def process_add_student_name(message: Message, state: FSMContext):
    """Введення ПІБ нового студента"""
    user = await get_user(message.from_user.id)

    if message.text == "❌ Скасувати":
        await state.clear()
        await message.answer("Скасовано", reply_markup=get_main_menu(user.role))
        return

    name = message.text.strip()
    if len(name) < 3:
        await message.answer("❌ Занадто коротке ім'я. Введіть повне ПІБ:")
        return

    await state.update_data(new_student_name=name)
    await message.answer(
        f"➕ Додати студента:\n\n"
        f"ПІБ: {name}\n\n"
        f"Підтвердити?",
        reply_markup=get_confirm_keyboard()
    )
    await state.set_state(AddStudentStates.confirm)


@router.message(AddStudentStates.confirm, F.text)
async def confirm_add_student(message: Message, state: FSMContext):
    """Підтвердження додавання студента"""
    user = await get_user(message.from_user.id)

    if message.text == "❌ Скасувати":
        await state.clear()
        await message.answer("Скасовано", reply_markup=get_main_menu(user.role))
        return

    if message.text != "✅ Підтвердити":
        await message.answer("Натисніть кнопку")
        return

    data = await state.get_data()
    name = data["new_student_name"]

    from src.database.queries import get_next_fake_student_id
    placeholder_id = await get_next_fake_student_id()

    await create_user(
        telegram_id=placeholder_id,
        full_name=name,
        group_id=user.group_id,
        role=Role.STUDENT
    )
    await confirm_user(placeholder_id)

    await state.clear()
    await message.answer(
        f"✅ Студента {name} додано до групи.\n\n"
        f"Коли студент зареєструється у боті з таким самим ПІБ — "
        f"його буде підтверджено автоматично.",
        reply_markup=get_main_menu(user.role)
    )


@router.callback_query(F.data.startswith("student_delete_placeholder:"), curator_callback_filter)
async def delete_placeholder_student(callback: CallbackQuery):
    """Видалити запис попередньо доданого студента"""
    from src.database.connection import get_db

    student_id = int(callback.data.split(":")[1])
    student = await get_user(student_id)

    db = await get_db()
    await db.execute("DELETE FROM users WHERE telegram_id = ?", (student_id,))
    await db.commit()

    user = await get_user(callback.from_user.id)
    await callback.message.edit_text(f"🗑 Запис {student.full_name} видалено")
    await callback.message.answer("Головне меню:", reply_markup=get_main_menu(user.role))
