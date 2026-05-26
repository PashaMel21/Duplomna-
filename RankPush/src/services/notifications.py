"""
Сервіс сповіщень
"""
from datetime import date, timedelta
from aiogram import Bot
from src.database.queries import (
    get_students_by_group, get_subjects_by_group, get_group,
    get_upcoming_deadlines, get_user
)
from src.database.models import SubjectType, Role
from src.services.grades import GradeService
from src.services.attendance import AttendanceService
from src.services.schedule import ScheduleService
from src.config import GRADE_WARNING_AFTER_M1, GRADE_WARNING_AFTER_M2


class NotificationService:
    """Сервіс сповіщень"""

    def __init__(self, bot: Bot):
        self.bot = bot

    async def send_to_user(self, user_id: int, text: str):
        """Надіслати повідомлення користувачу"""
        try:
            await self.bot.send_message(user_id, text)
        except Exception as e:
            print(f"Помилка відправки повідомлення {user_id}: {e}")

    async def send_daily_schedule(self, group_id: int):
        """Надіслати щоденний розклад всім студентам групи"""
        students = await get_students_by_group(group_id)
        schedule, week_type, day_name = await ScheduleService.get_today_schedule(group_id)

        if not schedule:
            return  # Немає пар — не відправляємо

        week_name = ScheduleService.get_week_type_name(week_type)
        text = f"🌅 Доброго ранку!\n\n{ScheduleService.format_day_schedule(schedule, day_name)}\n\nТиждень: {week_name}"

        for student in students:
            await self.send_to_user(student.telegram_id, text)

    async def send_deadline_reminders(self, group_id: int, days_before: int):
        """Надіслати нагадування про дедлайни"""
        students = await get_students_by_group(group_id)
        subjects = await get_subjects_by_group(group_id)
        target_date = date.today() + timedelta(days=days_before)

        for subject in subjects:
            events = []

            if subject.type == SubjectType.RATED:
                if subject.kr1_date == target_date:
                    events.append(("КР1", 20))
                if subject.m1_date == target_date:
                    events.append(("Модуль 1", 30))
                if subject.kr2_date == target_date:
                    events.append(("КР2", 20))
                if subject.m2_date == target_date:
                    events.append(("Модуль 2", 30))
            else:
                if subject.pass_mid_date == target_date:
                    events.append(("Проміжна КР", 40))
                if subject.pass_final_date == target_date:
                    events.append(("Підсумкова КР", 60))

            for event_name, max_score in events:
                day_word = "днів" if days_before > 1 else "день"
                text = (
                    f"⏰ Нагадування!\n\n"
                    f"Через {days_before} {day_word} ({target_date.strftime('%d.%m')}):\n"
                    f"📚 {subject.name}\n"
                    f"📝 {event_name} (макс. {max_score} балів)"
                )

                for student in students:
                    await self.send_to_user(student.telegram_id, text)

    async def send_attendance_warning(
        self,
        student_id: int,
        subject_name: str,
        percent: float,
        level: int,
        group_id: int
    ):
        """Надіслати попередження про пропуски"""
        if level == 1:
            emoji = "🟡"
            title = "Попередження"
        elif level == 2:
            emoji = "🟠"
            title = "Увага!"
        else:
            emoji = "🔴"
            title = "КРИТИЧНО!"

        text = (
            f"{emoji} {title}\n\n"
            f"Ваші пропуски по предмету «{subject_name}» досягли {percent:.1f}%.\n\n"
        )

        if level == 1:
            text += "Будь ласка, не пропускайте заняття без поважних причин."
        elif level == 2:
            text += "Якщо пропуски продовжаться, куратор буде повідомлений."
        else:
            text += "Куратор отримав сповіщення про критичний рівень пропусків."

        await self.send_to_user(student_id, text)

        # Сповіщення куратору при рівні 2+
        if level >= 2:
            group = await get_group(group_id)
            if group and group.curator_id:
                student = await get_user(student_id)
                curator_text = (
                    f"{emoji} Сповіщення про пропуски\n\n"
                    f"Студент: {student.full_name}\n"
                    f"Предмет: {subject_name}\n"
                    f"Пропуски: {percent:.1f}%"
                )
                await self.send_to_user(group.curator_id, curator_text)

    async def send_low_rating_warning(
        self,
        student_id: int,
        subject_name: str,
        current_rating: int,
        max_possible: int
    ):
        """Надіслати попередження про низький рейтинг"""
        text = (
            f"⚠️ Увага: низький рейтинг\n\n"
            f"Предмет: {subject_name}\n"
            f"Поточний бал: {current_rating}\n"
            f"Максимально можливо набрати: {max_possible}\n\n"
            f"Зверніть увагу на цей предмет!"
        )
        await self.send_to_user(student_id, text)

    async def generate_weekly_report(self, group_id: int) -> str:
        """Згенерувати тижневий звіт для куратора"""
        group = await get_group(group_id)
        students = await get_students_by_group(group_id)
        subjects = await get_subjects_by_group(group_id)

        lines = [f"📊 Тижневий звіт по групі {group.name}\n"]

        # Блок 1: Зона ризику по успішності
        lines.append("🎓 ЗОНА РИЗИКУ ПО УСПІШНОСТІ:")
        at_risk_grades = []

        for student in students:
            for subject in subjects:
                if subject.type != SubjectType.RATED:
                    continue

                rating = await GradeService.calculate_semester_rating(
                    student.telegram_id, subject.id
                )
                needs_warning, reason = await GradeService.check_low_rating_warning(
                    student.telegram_id, subject.id
                )

                if needs_warning:
                    at_risk_grades.append(f"  • {student.full_name} — {subject.name}: {reason}")

        if at_risk_grades:
            lines.extend(at_risk_grades)
        else:
            lines.append("  Немає студентів у зоні ризику")

        lines.append("")

        # Блок 2: Зона ризику по відвідуваності
        lines.append("📋 ЗОНА РИЗИКУ ПО ВІДВІДУВАНОСТІ:")
        at_risk_attendance = await AttendanceService.get_at_risk_students(group_id)

        if at_risk_attendance:
            for item in at_risk_attendance:
                lines.append(
                    f"  • {item['student'].full_name} — {item['subject'].name}: "
                    f"{item['percent']:.1f}% пропусків"
                )
        else:
            lines.append("  Немає студентів у зоні ризику")

        lines.append("")

        # Блок 3: Найближчі дедлайни
        lines.append("📅 НАЙБЛИЖЧІ ДЕДЛАЙНИ (7 днів):")
        deadlines = await get_upcoming_deadlines(group_id, days=7)

        if deadlines:
            for subject, event_type, event_date in deadlines:
                lines.append(f"  • {event_date.strftime('%d.%m')} — {subject.name}: {event_type}")
        else:
            lines.append("  Немає запланованих подій")

        return "\n".join(lines)

    async def send_weekly_report(self, group_id: int):
        """Надіслати тижневий звіт куратору"""
        group = await get_group(group_id)
        if not group or not group.curator_id:
            return

        report = await self.generate_weekly_report(group_id)
        await self.send_to_user(group.curator_id, report)
