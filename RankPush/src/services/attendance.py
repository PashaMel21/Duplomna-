"""
Сервіс для роботи з відвідуваністю
"""
from src.database.queries import (
    get_student_attendance, get_conducted_lessons_count,
    get_student_absences_count, get_subjects_by_group, get_user
)
from src.database.models import Subject
from src.config import ATTENDANCE_WARNING_YELLOW, ATTENDANCE_WARNING_RED, ATTENDANCE_CRITICAL


class AttendanceService:
    """Сервіс відвідуваності"""

    @staticmethod
    async def calculate_absence_percent(student_id: int, subject_id: int, group_id: int) -> float:
        """Порахувати відсоток пропусків студента по предмету"""
        total_lessons = await get_conducted_lessons_count(group_id, subject_id)
        if total_lessons == 0:
            return 0.0

        absences = await get_student_absences_count(student_id, subject_id)
        return (absences / total_lessons) * 100

    @staticmethod
    def get_absence_status(percent: float) -> tuple[str, str]:
        """
        Отримати статус відвідуваності.
        Повертає (emoji, текст)
        """
        if percent >= ATTENDANCE_CRITICAL:
            return "🔴", "КРИТИЧНО"
        elif percent >= ATTENDANCE_WARNING_RED:
            return "🟠", "Небезпека"
        elif percent >= ATTENDANCE_WARNING_YELLOW:
            return "🟡", "Попередження"
        else:
            return "🟢", "Норма"

    @staticmethod
    async def check_threshold_crossed(
        student_id: int,
        subject_id: int,
        group_id: int,
        old_percent: float = None
    ) -> tuple[int, str]:
        """
        Перевірити чи перетнуто поріг пропусків.
        Повертає (рівень попередження, текст) або (0, "") якщо не перетнуто.
        Рівні: 1 = жовте, 2 = червоне, 3 = критичне
        """
        new_percent = await AttendanceService.calculate_absence_percent(student_id, subject_id, group_id)

        if old_percent is None:
            old_percent = 0

        # Перевіряємо перетин порогів
        if old_percent < ATTENDANCE_CRITICAL <= new_percent:
            return 3, f"Критичний рівень пропусків: {new_percent:.1f}%"
        elif old_percent < ATTENDANCE_WARNING_RED <= new_percent:
            return 2, f"Високий рівень пропусків: {new_percent:.1f}%"
        elif old_percent < ATTENDANCE_WARNING_YELLOW <= new_percent:
            return 1, f"Попередження про пропуски: {new_percent:.1f}%"

        return 0, ""

    @staticmethod
    async def get_student_attendance_summary(student_id: int, group_id: int) -> list[dict]:
        """Отримати зведену таблицю відвідуваності студента"""
        subjects = await get_subjects_by_group(group_id)
        result = []

        for subject in subjects:
            total = await get_conducted_lessons_count(group_id, subject.id)
            absences = await get_student_absences_count(student_id, subject.id)
            percent = (absences / total * 100) if total > 0 else 0

            emoji, status_text = AttendanceService.get_absence_status(percent)

            result.append({
                "subject": subject,
                "total_lessons": total,
                "absences": absences,
                "percent": percent,
                "emoji": emoji,
                "status": status_text
            })

        return result

    @staticmethod
    async def get_at_risk_students(group_id: int, threshold: float = ATTENDANCE_WARNING_RED) -> list[dict]:
        """Отримати студентів з високим рівнем пропусків"""
        from src.database.queries import get_students_by_group

        students = await get_students_by_group(group_id)
        subjects = await get_subjects_by_group(group_id)
        at_risk = []

        for student in students:
            for subject in subjects:
                percent = await AttendanceService.calculate_absence_percent(
                    student.telegram_id, subject.id, group_id
                )
                if percent >= threshold:
                    at_risk.append({
                        "student": student,
                        "subject": subject,
                        "percent": percent
                    })

        return at_risk
