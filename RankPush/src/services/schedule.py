"""
Сервіс для роботи з розкладом
"""
from datetime import date, timedelta
from src.database.queries import get_schedule_for_day, get_schedule_for_week, get_group
from src.database.models import WeekType, ScheduleItem, Group, SubjectType


class ScheduleService:
    """Сервіс розкладу"""

    DAY_NAMES = ["Понеділок", "Вівторок", "Середа", "Четвер", "П'ятниця", "Субота", "Неділя"]
    LESSON_TIMES = {
        1: "08:30 - 09:50",
        2: "10:00 - 11:20",
        3: "11:30 - 12:50",
        4: "13:00 - 14:20",
        5: "14:30 - 15:50",
        6: "16:00 - 17:20",
        7: "17:30 - 18:50",
        8: "19:00 - 20:20",
    }

    # Завжди використовуємо один тип тижня (без чисельника/знаменника)
    DEFAULT_WEEK_TYPE = WeekType.NUMERATOR

    @staticmethod
    async def get_today_schedule(group_id: int) -> tuple[list[ScheduleItem], str]:
        """Отримати розклад на сьогодні"""
        today = date.today()
        day_of_week = today.weekday()

        if day_of_week == 6:  # Неділя
            return [], "Сьогодні неділя — вихідний"

        schedule = await get_schedule_for_day(group_id, ScheduleService.DEFAULT_WEEK_TYPE, day_of_week)
        day_name = ScheduleService.DAY_NAMES[day_of_week]
        return schedule, day_name

    @staticmethod
    async def get_tomorrow_schedule(group_id: int) -> tuple[list[ScheduleItem], str]:
        """Отримати розклад на завтра"""
        tomorrow = date.today() + timedelta(days=1)
        day_of_week = tomorrow.weekday()

        if day_of_week == 6:  # Неділя
            return [], "Завтра неділя — вихідний"

        schedule = await get_schedule_for_day(group_id, ScheduleService.DEFAULT_WEEK_TYPE, day_of_week)
        day_name = ScheduleService.DAY_NAMES[day_of_week]
        return schedule, day_name

    @staticmethod
    async def get_week_schedule(group_id: int) -> dict[int, list[ScheduleItem]]:
        """Отримати розклад на тиждень"""
        all_items = await get_schedule_for_week(group_id, ScheduleService.DEFAULT_WEEK_TYPE)

        # Групуємо по днях
        by_day = {}
        for item in all_items:
            if item.day_of_week not in by_day:
                by_day[item.day_of_week] = []
            by_day[item.day_of_week].append(item)

        return by_day

    @staticmethod
    def format_schedule_item(item: ScheduleItem) -> str:
        """Форматувати один елемент розкладу"""
        time = ScheduleService.LESSON_TIMES.get(item.lesson_number, "")
        classroom = f" ({item.classroom})" if item.classroom else ""
        return f"{item.lesson_number}. {time} — {item.subject_name}{classroom}"

    @staticmethod
    def format_day_schedule(items: list[ScheduleItem], day_name: str) -> str:
        """Форматувати розклад на день"""
        if not items:
            return f"📅 {day_name}\nПар немає"

        lines = [f"📅 {day_name}"]
        for item in sorted(items, key=lambda x: x.lesson_number):
            lines.append(ScheduleService.format_schedule_item(item))

        return "\n".join(lines)

    @staticmethod
    async def format_week_schedule(group_id: int) -> str:
        """Форматувати розклад на тиждень"""
        by_day = await ScheduleService.get_week_schedule(group_id)

        lines = ["📚 Розклад на тиждень\n"]

        for day_idx in range(6):  # Пн-Сб
            items = by_day.get(day_idx, [])
            day_name = ScheduleService.DAY_NAMES[day_idx]
            if items:
                lines.append(ScheduleService.format_day_schedule(items, day_name))
                lines.append("")  # Порожній рядок між днями

        return "\n".join(lines).strip()

    @staticmethod
    def calculate_deadline_dates(semester_start: date, subject_type: SubjectType) -> dict:
        """
        Автоматичний розрахунок дедлайнів на основі дати початку семестру.
        Семестр ділиться на 4 частини (приблизно по 4 тижні):
        - Рейтингові: КР1 (тиждень 4), М1 (8), КР2 (12), М2 (16)
        - Залікові: проміжна (8), підсумкова (16)
        """
        if not semester_start:
            return {}

        # Стандартний семестр ~17 тижнів
        week4 = semester_start + timedelta(weeks=4)
        week8 = semester_start + timedelta(weeks=8)
        week12 = semester_start + timedelta(weeks=12)
        week16 = semester_start + timedelta(weeks=16)

        if subject_type == SubjectType.RATED:
            return {
                "kr1_date": week4,
                "m1_date": week8,
                "kr2_date": week12,
                "m2_date": week16,
            }
        else:  # PASS
            return {
                "pass_mid_date": week8,
                "pass_final_date": week16,
            }
