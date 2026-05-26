"""
Загальні обробники: /start, /cancel, /help, команди розробника
"""
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext

from src.database.queries import (
    get_user, create_user, get_group_by_name, create_group,
    get_group_by_curator, get_group, confirm_user, set_user_role,
    set_group_curator
)
from src.database.models import Role
from src.states.fsm import RegistrationStates
from src.keyboards.menus import (
    get_main_menu, get_cancel_keyboard, get_confirm_keyboard, remove_keyboard
)
from src.keyboards.inline import get_role_select_keyboard
from src.config import DEV_MODE

router = Router()


# ============== DEV MODE: ВИБІР РОЛІ ПРИ СТАРТІ ==============

@router.callback_query(lambda c: c.data and c.data.startswith("dev_role:"))
async def dev_select_role(callback: CallbackQuery, state: FSMContext):
    """Обробка вибору ролі в DEV_MODE"""
    if not DEV_MODE:
        await callback.answer("DEV_MODE вимкнено")
        return

    role_str = callback.data.split(":")[1]
    role_map = {
        "student": Role.STUDENT,
        "curator": Role.CURATOR
    }
    selected_role = role_map.get(role_str, Role.STUDENT)

    user = await get_user(callback.from_user.id)

    if user:
        # Користувач існує — змінюємо роль
        await set_user_role(user.telegram_id, selected_role)

        if selected_role == Role.CURATOR:
            await set_group_curator(user.group_id, user.telegram_id)

        await callback.message.edit_text(
            f"✅ Роль: {_get_role_name(selected_role)}\n\n"
            f"Група: ІПЗд-22-1"
        )
        await callback.message.answer(
            "Головне меню:",
            reply_markup=get_main_menu(selected_role)
        )
    else:
        # Новий користувач — створюємо з вибраною роллю
        group = await get_group_by_name("ІПЗд-22-1")
        if not group:
            group = await create_group("ІПЗд-22-1", curator_id=callback.from_user.id)

        await create_user(
            telegram_id=callback.from_user.id,
            full_name=callback.from_user.full_name or "Тестовий користувач",
            group_id=group.id,
            role=selected_role
        )
        await confirm_user(callback.from_user.id)

        if selected_role == Role.CURATOR:
            await set_group_curator(group.id, callback.from_user.id)

        await callback.message.edit_text(
            f"✅ Зареєстровано як: {_get_role_name(selected_role)}\n\n"
            f"Група: ІПЗд-22-1"
        )
        await callback.message.answer(
            "Головне меню:",
            reply_markup=get_main_menu(selected_role)
        )

    await callback.answer()


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    """Обробка команди /start"""
    await state.clear()

    # DEV_MODE: завжди показуємо вибір ролі
    if DEV_MODE:
        await message.answer(
            "🛠 *DEV MODE*\n\n"
            "Оберіть роль для тестування:",
            reply_markup=get_role_select_keyboard(),
            parse_mode="Markdown"
        )
        return

    user = await get_user(message.from_user.id)

    if user:
        if not user.is_confirmed:
            await message.answer(
                "⏳ Ваша реєстрація очікує підтвердження куратором.\n"
                "Будь ласка, зачекайте."
            )
            return

        group = await get_group(user.group_id)
        group_name = group.name if group else "Невідома"

        await message.answer(
            f"👋 Вітаю, {user.full_name}!\n"
            f"Група: {group_name}\n"
            f"Роль: {_get_role_name(user.role)}",
            reply_markup=get_main_menu(user.role)
        )
    else:
        # Перевіряємо чи це куратор (за ID групи де він curator_id)
        group = await get_group_by_curator(message.from_user.id)
        if group:
            # Це куратор — створюємо йому акаунт автоматично
            await create_user(
                telegram_id=message.from_user.id,
                full_name=message.from_user.full_name or "Куратор",
                group_id=group.id,
                role=Role.CURATOR
            )
            from src.database.queries import confirm_user
            await confirm_user(message.from_user.id)

            await message.answer(
                f"👋 Вітаю, куратор групи {group.name}!",
                reply_markup=get_main_menu(Role.CURATOR)
            )
        else:
            # Новий користувач — починаємо реєстрацію
            await message.answer(
                "👋 Вітаю у боті Розклад УКД!\n\n"
                "Для реєстрації введіть своє прізвище та ім'я:",
                reply_markup=get_cancel_keyboard()
            )
            await state.set_state(RegistrationStates.waiting_full_name)


@router.message(RegistrationStates.waiting_full_name)
async def process_full_name(message: Message, state: FSMContext):
    """Обробка введення ПІБ"""
    if message.text == "❌ Скасувати":
        await state.clear()
        await message.answer("Реєстрацію скасовано.", reply_markup=remove_keyboard())
        return

    full_name = message.text.strip()
    if len(full_name) < 3:
        await message.answer("❌ Занадто коротке ім'я. Введіть повне прізвище та ім'я:")
        return

    await state.update_data(full_name=full_name)
    await message.answer(
        f"✅ {full_name}\n\nТепер введіть назву вашої групи (наприклад: КН-21):",
        reply_markup=get_cancel_keyboard()
    )
    await state.set_state(RegistrationStates.waiting_group_name)


@router.message(RegistrationStates.waiting_group_name)
async def process_group_name(message: Message, state: FSMContext):
    """Обробка введення назви групи"""
    if message.text == "❌ Скасувати":
        await state.clear()
        await message.answer("Реєстрацію скасовано.", reply_markup=remove_keyboard())
        return

    group_name = message.text.strip().upper()
    data = await state.get_data()

    # Шукаємо або створюємо групу
    group = await get_group_by_name(group_name)
    if not group:
        # Створюємо нову групу без куратора
        group = await create_group(group_name)

    await state.update_data(group_id=group.id, group_name=group_name)

    await message.answer(
        f"📝 Перевірте дані:\n\n"
        f"Ім'я: {data['full_name']}\n"
        f"Група: {group_name}\n\n"
        f"Все вірно?",
        reply_markup=get_confirm_keyboard()
    )
    await state.set_state(RegistrationStates.confirm_data)


@router.message(RegistrationStates.confirm_data)
async def confirm_registration(message: Message, state: FSMContext):
    """Підтвердження реєстрації"""
    if message.text == "❌ Скасувати":
        await state.clear()
        await message.answer("Реєстрацію скасовано.", reply_markup=remove_keyboard())
        return

    if message.text != "✅ Підтвердити":
        await message.answer("Натисніть кнопку для підтвердження або скасування.")
        return

    data = await state.get_data()

    await state.clear()

    # DEV_MODE: автопідтвердження
    if DEV_MODE:
        await create_user(
            telegram_id=message.from_user.id,
            full_name=data["full_name"],
            group_id=data["group_id"],
            role=Role.STUDENT
        )
        await confirm_user(message.from_user.id)
        await message.answer(
            f"✅ Реєстрацію завершено! (DEV MODE: автопідтвердження)\n\n"
            f"Ім'я: {data['full_name']}\n"
            f"Група: {data['group_name']}\n\n"
            f"Використовуйте /switch для зміни ролі.",
            reply_markup=get_main_menu(Role.STUDENT)
        )
        return

    # Звичайна реєстрація — чекати підтвердження куратора
    await create_user(
        telegram_id=message.from_user.id,
        full_name=data["full_name"],
        group_id=data["group_id"],
        role=Role.STUDENT
    )

    # Сповіщаємо куратора про нову реєстрацію
    group = await get_group(data["group_id"])
    if group and group.curator_id:
        from aiogram import Bot
        bot: Bot = message.bot
        try:
            await bot.send_message(
                group.curator_id,
                f"📥 Нова заявка на реєстрацію:\n\n"
                f"Ім'я: {data['full_name']}\n"
                f"Група: {data['group_name']}\n\n"
                f"Перейдіть у «✅ Підтвердити реєстрації» для підтвердження."
            )
        except Exception:
            pass

    await message.answer(
        "✅ Заявку надіслано!\n\n"
        "Очікуйте підтвердження куратором. "
        "Після підтвердження ви отримаєте повідомлення.",
        reply_markup=remove_keyboard()
    )


@router.message(Command("cancel"))
@router.message(F.text == "❌ Скасувати")
async def cmd_cancel(message: Message, state: FSMContext):
    """Скасування поточної дії"""
    current_state = await state.get_state()
    if current_state is None:
        await message.answer("Немає активних дій для скасування.")
        return

    await state.clear()

    user = await get_user(message.from_user.id)
    if user and user.is_confirmed:
        await message.answer("❌ Дію скасовано.", reply_markup=get_main_menu(user.role))
    else:
        await message.answer("❌ Дію скасовано.", reply_markup=remove_keyboard())


@router.message(Command("help"))
async def cmd_help(message: Message):
    """Команда /help"""
    help_text = """📚 *Розклад УКД — Система контролю успішності*

*Що це таке?*
Telegram-бот для обліку успішності студентів за модульно-рейтинговою системою (МРС).

━━━━━━━━━━━━━━━━━━━━

*📊 Система оцінювання*

*Рейтингові предмети* (100 балів):
• КР1 — до 20 балів
• М1 — до 30 балів
• КР2 — до 20 балів
• М2 — до 30 балів

*Залікові предмети* (100 балів):
• Проміжна КР — до 40 балів
• Підсумкова КР — до 60 балів

*Шкала ECTS:*
• 90-100 → A (відмінно)
• 82-89 → B (дуже добре)
• 75-81 → C (добре)
• 67-74 → D (задовільно)
• 60-66 → E (достатньо)
• <60 → F (незадовільно)

━━━━━━━━━━━━━━━━━━━━

*Команди:*
/start — головне меню
/cancel — скасувати дію
/help — ця довідка
"""

    await message.answer(help_text, parse_mode="Markdown")


@router.message(F.text == "🔙 Назад")
async def go_back(message: Message, state: FSMContext):
    """Повернення в головне меню"""
    await state.clear()
    user = await get_user(message.from_user.id)
    if user and user.is_confirmed:
        await message.answer("Головне меню:", reply_markup=get_main_menu(user.role))
    else:
        await message.answer("Використайте /start")


def _get_role_name(role: Role) -> str:
    """Отримати назву ролі"""
    names = {
        Role.STUDENT: "Студент",
        Role.CURATOR: "Куратор"
    }
    return names.get(role, "Невідомо")


# ============== DEV MODE КОМАНДИ ==============

@router.message(Command("switch"))
async def cmd_switch_role(message: Message, state: FSMContext):
    """Перемикання ролі (тільки в DEV_MODE)"""
    if not DEV_MODE:
        await message.answer("Ця команда доступна тільки в режимі розробки.")
        return

    await state.clear()
    user = await get_user(message.from_user.id)

    if not user:
        await message.answer("Спочатку зареєструйтесь через /start")
        return

    # Визначаємо наступну роль по колу
    role_cycle = [Role.STUDENT, Role.CURATOR]
    current_idx = role_cycle.index(user.role) if user.role in role_cycle else 0
    next_idx = (current_idx + 1) % len(role_cycle)
    new_role = role_cycle[next_idx]

    await set_user_role(user.telegram_id, new_role)

    # Якщо стає куратором — призначаємо куратором групи
    if new_role == Role.CURATOR:
        await set_group_curator(user.group_id, user.telegram_id)

    await message.answer(
        f"🔄 Роль змінено: {_get_role_name(user.role)} → {_get_role_name(new_role)}",
        reply_markup=get_main_menu(new_role)
    )


@router.message(Command("dev"))
async def cmd_dev_info(message: Message):
    """Інформація про режим розробки"""
    if not DEV_MODE:
        await message.answer("DEV_MODE вимкнено. Увімкніть в .env")
        return

    user = await get_user(message.from_user.id)
    group = await get_group(user.group_id) if user else None

    text = (
        "🛠 *DEV MODE* увімкнено\n\n"
        "*Доступні команди:*\n"
        "/switch — перемикання ролі (студент → куратор)\n"
        "/dev — ця довідка\n"
        "/reset — скидання даних і перереєстрація\n\n"
    )

    if user:
        text += (
            f"*Ваші дані:*\n"
            f"ID: `{user.telegram_id}`\n"
            f"Ім'я: {user.full_name}\n"
            f"Роль: {_get_role_name(user.role)}\n"
            f"Група: {group.name if group else 'Немає'}\n"
            f"Підтверджено: {'Так' if user.is_confirmed else 'Ні'}"
        )
    else:
        text += "Ви ще не зареєстровані. Використайте /start"

    await message.answer(text, parse_mode="Markdown")


@router.message(Command("reset"))
async def cmd_reset(message: Message, state: FSMContext):
    """Скидання облікового запису (DEV_MODE)"""
    if not DEV_MODE:
        await message.answer("Ця команда доступна тільки в режимі розробки.")
        return

    await state.clear()
    user = await get_user(message.from_user.id)

    if user:
        from src.database.connection import get_db
        db = await get_db()
        await db.execute("DELETE FROM users WHERE telegram_id = ?", (message.from_user.id,))
        await db.commit()
        await message.answer(
            "🗑 Обліковий запис видалено.\n\n"
            "Натисніть /start для повторної реєстрації.",
            reply_markup=remove_keyboard()
        )
    else:
        await message.answer("У вас немає облікового запису.", reply_markup=remove_keyboard())


# ============== ВХІДНІ ПОВІДОМЛЕННЯ ==============

@router.message(F.text == "📨 Вхідні")
async def show_inbox(message: Message):
    """Показати вхідні повідомлення залежно від ролі"""
    from src.database.queries import get_students_by_group, mark_all_read
    from src.database.connection import get_db

    user = await get_user(message.from_user.id)
    if not user or not user.is_confirmed:
        await message.answer("Ви не авторизовані")
        return

    group = await get_group(user.group_id)
    db = await get_db()

    # В DEV_MODE показуємо повідомлення по РОЛІ:
    # - Куратор бачить повідомлення ВІД студентів (sender = студент)
    # - Студент бачить повідомлення ВІД куратора (sender = куратор)
    if user.role == Role.CURATOR:
        # Куратор бачить повідомлення від студентів
        students = await get_students_by_group(user.group_id)
        student_ids = [s.telegram_id for s in students]
        if student_ids:
            placeholders = ",".join("?" * len(student_ids))
            cursor = await db.execute(
                f"SELECT * FROM messages WHERE sender_id IN ({placeholders}) "
                f"AND receiver_id = ? ORDER BY sent_at DESC LIMIT 20",
                (*student_ids, group.curator_id)
            )
        else:
            cursor = await db.execute("SELECT * FROM messages WHERE 1=0")
    else:
        # Студент бачить повідомлення від куратора
        cursor = await db.execute(
            "SELECT * FROM messages WHERE sender_id = ? "
            "AND receiver_id IN (SELECT telegram_id FROM users WHERE group_id = ? AND role != 'curator') "
            "ORDER BY sent_at DESC LIMIT 20",
            (group.curator_id, user.group_id)
        )

    rows = await cursor.fetchall()

    if not rows:
        await message.answer(
            "📨 Вхідні порожні\n\nНемає повідомлень.",
            reply_markup=get_main_menu(user.role)
        )
        return

    text = f"📨 *Вхідні повідомлення* ({len(rows)})\n\n"

    for row in rows[:10]:
        sender = await get_user(row["sender_id"])
        sender_name = sender.full_name if sender else f"ID:{row['sender_id']}"
        from datetime import datetime
        sent_at = datetime.fromisoformat(row["sent_at"])
        time_str = sent_at.strftime("%d.%m %H:%M")

        # Скорочуємо текст повідомлення
        msg_text = row["text"]
        if len(msg_text) > 100:
            msg_text = msg_text[:100] + "..."

        text += f"━━━━━━━━━━━━━━━━━━━━\n"
        text += f"*Від:* {sender_name}\n"
        text += f"*Час:* {time_str}\n"
        text += f"{msg_text}\n"

    if len(rows) > 10:
        text += f"\n...та ще {len(rows) - 10} повідомлень"

    await message.answer(text, parse_mode="Markdown", reply_markup=get_main_menu(user.role))


@router.message(Command("quicksetup"))
async def cmd_quick_setup(message: Message, state: FSMContext):
    """Швидке налаштування групи для тестування (DEV_MODE)"""
    if not DEV_MODE:
        await message.answer("Ця команда доступна тільки в режимі розробки.")
        return

    await state.clear()

    # Створюємо або знаходимо тестову групу
    group = await get_group_by_name("TEST-DEV")
    if not group:
        group = await create_group("TEST-DEV", curator_id=message.from_user.id)

        # Встановлюємо налаштування групи
        from src.database.queries import update_group_settings
        from src.database.models import WeekType
        from datetime import date
        await update_group_settings(group.id, WeekType.NUMERATOR, date.today())

    # Видаляємо старий акаунт якщо є
    existing = await get_user(message.from_user.id)
    if existing:
        from src.database.connection import get_db
        db = await get_db()
        await db.execute("DELETE FROM users WHERE telegram_id = ?", (message.from_user.id,))
        await db.commit()

    # Створюємо куратора
    await create_user(
        telegram_id=message.from_user.id,
        full_name=message.from_user.full_name or "Тест Куратор",
        group_id=group.id,
        role=Role.CURATOR
    )
    await confirm_user(message.from_user.id)
    await set_group_curator(group.id, message.from_user.id)

    # Додаємо тестові предмети
    from src.database.queries import get_subjects_by_group, create_subject
    from src.database.models import SubjectType
    subjects = await get_subjects_by_group(group.id)
    if not subjects:
        await create_subject(group.id, "Основи програмування", SubjectType.RATED)
        await create_subject(group.id, "Бази даних", SubjectType.RATED)
        await create_subject(group.id, "Комп'ютерні мережі", SubjectType.RATED)
        await create_subject(group.id, "Дискретна математика", SubjectType.RATED)
        await create_subject(group.id, "Алгоритми та структури даних", SubjectType.RATED)

    await message.answer(
        f"✅ Швидке налаштування завершено!\n\n"
        f"Група: TEST-DEV (ID: {group.id})\n"
        f"Ви: Куратор\n\n"
        f"Команди:\n"
        f"/switch — змінити роль\n"
        f"/dev — інформація DEV режиму",
        reply_markup=get_main_menu(Role.CURATOR)
    )
