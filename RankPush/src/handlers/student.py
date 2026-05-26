"""
Обробники для студентів: розклад, оцінки, пропуски, повідомлення
"""
from aiogram import Router, F
from aiogram.types import Message
from aiogram.fsm.context import FSMContext

from src.database.queries import get_user, get_group, get_subjects_by_group
from src.database.models import Role, SubjectType
from src.services.grades import GradeService
from src.services.attendance import AttendanceService
from src.services.schedule import ScheduleService
from src.states.fsm import MessageStates
from src.keyboards.menus import (
    get_main_menu, get_schedule_menu, get_cancel_keyboard
)
from src.handlers.filters import confirmed_user_filter

router = Router()
router.message.filter(confirmed_user_filter)


# ============== РОЗКЛАД ==============

@router.message(F.text == "📅 Розклад")
async def show_schedule_menu(message: Message):
    """Показати меню розкладу"""
    await message.answer("Оберіть період:", reply_markup=get_schedule_menu())


@router.message(F.text == "📅 На сьогодні")
async def show_today_schedule(message: Message):
    """Показати розклад на сьогодні"""
    user = await get_user(message.from_user.id)
    if not user:
        return

    schedule, day_name = await ScheduleService.get_today_schedule(user.group_id)

    if not schedule and "неділя" in day_name.lower():
        await message.answer(day_name)
        return

    if not schedule:
        await message.answer(f"📅 {day_name}\n\nПар немає")
        return

    text = ScheduleService.format_day_schedule(schedule, day_name)
    await message.answer(text)


@router.message(F.text == "📅 На завтра")
async def show_tomorrow_schedule(message: Message):
    """Показати розклад на завтра"""
    user = await get_user(message.from_user.id)
    if not user:
        return

    schedule, day_name = await ScheduleService.get_tomorrow_schedule(user.group_id)

    if not schedule and "неділя" in day_name.lower():
        await message.answer(day_name)
        return

    if not schedule:
        await message.answer(f"📅 Завтра ({day_name})\n\nПар немає")
        return

    text = f"📅 Завтра ({day_name})\n\n"
    for item in sorted(schedule, key=lambda x: x.lesson_number):
        text += ScheduleService.format_schedule_item(item) + "\n"

    await message.answer(text)


@router.message(F.text == "📅 На тиждень")
async def show_week_schedule(message: Message):
    """Показати розклад на тиждень"""
    user = await get_user(message.from_user.id)
    if not user:
        return

    text = await ScheduleService.format_week_schedule(user.group_id)
    if not text.strip():
        await message.answer("Розклад ще не введено")
        return

    await message.answer(text)


# ============== ОЦІНКИ ==============

@router.message(F.text == "📊 Мої оцінки")
async def show_grades(message: Message):
    """Показати оцінки студента"""
    user = await get_user(message.from_user.id)
    if not user:
        return

    summary = await GradeService.get_student_grades_summary(
        user.telegram_id, user.group_id
    )

    if not summary:
        await message.answer("Предмети ще не додано")
        return

    lines = ["📊 *Мої оцінки*\n"]

    for item in summary:
        subject = item["subject"]
        grades = item["grades"]
        rating = item["rating"]
        max_possible = item["max_possible"]
        status = item["status"]

        lines.append(f"\n📚 *{subject.name}*")

        if subject.type == SubjectType.RATED:
            kr1 = grades.get("kr1", "—")
            m1 = grades.get("m1", "—")
            kr2 = grades.get("kr2", "—")
            m2 = grades.get("m2", "—")
            lines.append(f"КР1: {kr1} | М1: {m1} | КР2: {kr2} | М2: {m2}")
        else:
            mid = grades.get("pass_mid", "—")
            final = grades.get("pass_final", "—")
            lines.append(f"Проміжна: {mid} | Підсумкова: {final}")

        lines.append(f"Рейтинг: {rating} (макс. можливо: {max_possible})")
        lines.append(status)

    await message.answer("\n".join(lines), parse_mode="Markdown")


# ============== ПРОПУСКИ ==============

@router.message(F.text == "📋 Мої пропуски")
async def show_attendance(message: Message):
    """Показати пропуски студента"""
    user = await get_user(message.from_user.id)
    if not user:
        return

    summary = await AttendanceService.get_student_attendance_summary(
        user.telegram_id, user.group_id
    )

    if not summary:
        await message.answer("Предмети ще не додано")
        return

    lines = ["📋 *Мої пропуски*\n"]

    for item in summary:
        subject = item["subject"]
        total = item["total_lessons"]
        absences = item["absences"]
        percent = item["percent"]
        emoji = item["emoji"]
        status = item["status"]

        lines.append(f"\n📚 *{subject.name}*")
        if total > 0:
            lines.append(f"Пропущено: {absences} з {total} ({percent:.1f}%)")
            lines.append(f"{emoji} {status}")
        else:
            lines.append("Занять ще не проводилось")

    await message.answer("\n".join(lines), parse_mode="Markdown")


# ============== НАПИСАТИ КУРАТОРУ ==============

@router.message(F.text == "✉️ Написати куратору")
async def start_message_to_curator(message: Message, state: FSMContext):
    """Почати написання повідомлення куратору"""
    user = await get_user(message.from_user.id)
    if user.role == Role.CURATOR:
        await message.answer("Ви куратор, ця функція для студентів")
        return

    group = await get_group(user.group_id)
    if not group or not group.curator_id:
        await message.answer("❌ Куратор не призначений для вашої групи")
        return

    await message.answer(
        "✉️ Введіть текст повідомлення для куратора:",
        reply_markup=get_cancel_keyboard()
    )
    await state.set_state(MessageStates.input_message)


@router.message(MessageStates.input_message, F.text)
async def process_message_to_curator(message: Message, state: FSMContext):
    """Обробка повідомлення куратору"""
    if message.text == "❌ Скасувати":
        await state.clear()
        user = await get_user(message.from_user.id)
        await message.answer("Скасовано", reply_markup=get_main_menu(user.role))
        return

    user = await get_user(message.from_user.id)
    group = await get_group(user.group_id)

    if not group or not group.curator_id:
        await state.clear()
        await message.answer(
            "❌ Куратор не призначений для вашої групи",
            reply_markup=get_main_menu(user.role)
        )
        return

    from src.services.messaging import MessagingService

    success = await MessagingService.send_to_user(
        bot=message.bot,
        recipient_id=group.curator_id,
        text=f"✉️ Повідомлення від студента:\n\n💬 {message.text}",
        sender_id=user.telegram_id,
        sender_role=user.role,
        group_id=user.group_id
    )

    await state.clear()

    if success:
        await message.answer(
            "✅ Повідомлення надіслано куратору",
            reply_markup=get_main_menu(user.role)
        )
    else:
        await message.answer(
            "⚠️ Повідомлення збережено.\n"
            "Куратор побачить його у «📨 Вхідні».",
            reply_markup=get_main_menu(user.role)
        )
