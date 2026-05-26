"""
Скрипт для початкового налаштування групи та куратора
Запустити перед першим використанням бота
"""
import asyncio
import sys

sys.path.insert(0, '.')

from src.database.connection import init_db, get_db, close_db
from src.database.queries import create_group, set_group_curator, get_group_by_name
from src.database.models import WeekType


async def setup():
    """Налаштування групи"""
    print("=" * 50)
    print("Розклад УКД — Налаштування групи")
    print("=" * 50)

    # Ініціалізація БД
    await init_db()
    print("✅ База даних ініціалізована")

    # Введення даних
    group_name = input("\nВведіть назву групи (наприклад, ІПЗд-22-1): ").strip().upper()

    if not group_name:
        print("❌ Назва групи не може бути порожньою")
        return

    # Перевіряємо чи існує група
    existing = await get_group_by_name(group_name)
    if existing:
        print(f"⚠️ Група {group_name} вже існує (ID: {existing.id})")
        update = input("Оновити налаштування? (так/ні): ").strip().lower()
        if update not in ("так", "yes", "y", "т"):
            print("Скасовано")
            return
        group = existing
    else:
        group = await create_group(group_name)
        print(f"✅ Створено групу {group_name} (ID: {group.id})")

    # Telegram ID куратора
    curator_id_str = input("\nВведіть Telegram ID куратора: ").strip()

    try:
        curator_id = int(curator_id_str)
    except ValueError:
        print("❌ ID повинен бути числом")
        return

    await set_group_curator(group.id, curator_id)
    print(f"✅ Куратор призначений (Telegram ID: {curator_id})")

    # Дата початку семестру
    from datetime import date
    from src.database.queries import update_group_settings

    semester_start_str = input("\nВведіть дату початку семестру (ДД.ММ.РРРР) або Enter щоб пропустити: ").strip()

    if semester_start_str:
        try:
            parts = semester_start_str.split(".")
            semester_start = date(int(parts[2]), int(parts[1]), int(parts[0]))
            await update_group_settings(group.id, semester_start=semester_start)
            print(f"✅ Дата початку семестру: {semester_start_str}")
        except (ValueError, IndexError):
            print("⚠️ Неправильний формат дати, пропущено")

    # Тип першого тижня
    week_parity_str = input("\nПерший тиждень семестру (1=чисельник, 2=знаменник) [1]: ").strip()

    if week_parity_str == "2":
        week_parity = WeekType.DENOMINATOR
    else:
        week_parity = WeekType.NUMERATOR

    await update_group_settings(group.id, week_parity=week_parity)
    print(f"✅ Перший тиждень: {'Чисельник' if week_parity == WeekType.NUMERATOR else 'Знаменник'}")

    await close_db()

    print("\n" + "=" * 50)
    print("✅ Налаштування завершено!")
    print("=" * 50)
    print(f"\nГрупа: {group_name}")
    print(f"ID групи: {group.id}")
    print(f"Telegram ID куратора: {curator_id}")
    print("\nТепер куратор може запустити бота командою /start")
    print("Студенти можуть реєструватися — куратор підтверджує їх у боті")


if __name__ == "__main__":
    asyncio.run(setup())
