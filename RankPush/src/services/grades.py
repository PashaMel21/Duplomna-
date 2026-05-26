"""
Сервіс для роботи з оцінками
"""
from src.database.queries import (
    get_student_grades, get_grade, set_grade, get_subject,
    get_subjects_by_group, get_rated_subjects
)
from src.database.models import GradeType, SubjectType, Subject, Grade
from src.config import MAX_KR, MAX_MODULE, MAX_PASS_MID, MAX_PASS_FINAL


class GradeService:
    """Сервіс оцінювання"""

    @staticmethod
    def get_max_score(grade_type: GradeType) -> int:
        """Отримати максимальний бал для типу оцінки"""
        max_scores = {
            GradeType.KR1: MAX_KR,
            GradeType.KR2: MAX_KR,
            GradeType.M1: MAX_MODULE,
            GradeType.M2: MAX_MODULE,
            GradeType.EXAM: 100,
            GradeType.PASS_MID: MAX_PASS_MID,
            GradeType.PASS_FINAL: MAX_PASS_FINAL,
        }
        return max_scores.get(grade_type, 0)

    @staticmethod
    def get_grade_types_for_subject(subject_type: SubjectType) -> list[GradeType]:
        """Отримати доступні типи оцінок для предмету"""
        if subject_type == SubjectType.RATED:
            return [GradeType.KR1, GradeType.M1, GradeType.KR2, GradeType.M2, GradeType.EXAM]
        else:
            return [GradeType.PASS_MID, GradeType.PASS_FINAL]

    @staticmethod
    def get_grade_type_name(grade_type: GradeType) -> str:
        """Отримати назву типу оцінки"""
        names = {
            GradeType.KR1: "КР1",
            GradeType.M1: "Модуль 1",
            GradeType.KR2: "КР2",
            GradeType.M2: "Модуль 2",
            GradeType.EXAM: "Екзамен",
            GradeType.PASS_MID: "Проміжна КР",
            GradeType.PASS_FINAL: "Підсумкова КР",
        }
        return names.get(grade_type, str(grade_type))

    @staticmethod
    async def calculate_semester_rating(student_id: int, subject_id: int) -> int:
        """Порахувати семестровий рейтинг студента по предмету"""
        grades = await get_student_grades(student_id, subject_id)
        subject = await get_subject(subject_id)

        if not subject:
            return 0

        total = 0
        if subject.type == SubjectType.RATED:
            # Рейтинговий предмет: КР1 + М1 + КР2 + М2
            for grade in grades:
                if grade.grade_type in (GradeType.KR1, GradeType.M1, GradeType.KR2, GradeType.M2):
                    total += grade.score
        else:
            # Заліковий предмет: проміжна + підсумкова
            for grade in grades:
                if grade.grade_type in (GradeType.PASS_MID, GradeType.PASS_FINAL):
                    total += grade.score

        return total

    @staticmethod
    async def calculate_max_possible(student_id: int, subject_id: int) -> int:
        """Порахувати максимально можливий бал до кінця семестру"""
        grades = await get_student_grades(student_id, subject_id)
        subject = await get_subject(subject_id)

        if not subject:
            return 0

        current = await GradeService.calculate_semester_rating(student_id, subject_id)
        graded_types = {g.grade_type for g in grades}

        remaining = 0
        if subject.type == SubjectType.RATED:
            for gt in [GradeType.KR1, GradeType.M1, GradeType.KR2, GradeType.M2]:
                if gt not in graded_types:
                    remaining += GradeService.get_max_score(gt)
        else:
            for gt in [GradeType.PASS_MID, GradeType.PASS_FINAL]:
                if gt not in graded_types:
                    remaining += GradeService.get_max_score(gt)

        return current + remaining

    @staticmethod
    def get_ects_grade(score: int) -> str:
        """Отримати оцінку ECTS (згідно специфікації)"""
        if score >= 90:
            return "A (відмінно)"
        elif score >= 82:
            return "B (дуже добре)"
        elif score >= 75:
            return "C (добре)"
        elif score >= 67:
            return "D (задовільно)"
        elif score >= 60:
            return "E (достатньо)"
        else:
            return "F (незадовільно)"

    @staticmethod
    def get_ects_letter(score: int) -> str:
        """Отримати букву ECTS без опису"""
        if score >= 90:
            return "A"
        elif score >= 82:
            return "B"
        elif score >= 75:
            return "C"
        elif score >= 67:
            return "D"
        elif score >= 60:
            return "E"
        else:
            return "F"

    @staticmethod
    def get_subject_status(semester_rating: int, subject_type: SubjectType, has_exam: bool = False) -> str:
        """Визначити статус по предмету"""
        if subject_type == SubjectType.RATED:
            if semester_rating >= 60:
                if has_exam:
                    return "✅ Складено (екзамен за бажанням)"
                return "✅ Складено"
            else:
                return "⚠️ Екзамен обов'язковий"
        else:
            if semester_rating >= 60:
                return "✅ Залік зараховано"
            else:
                return "❌ Залік не зараховано"

    @staticmethod
    async def get_student_grades_summary(student_id: int, group_id: int) -> list[dict]:
        """Отримати зведену таблицю оцінок студента"""
        subjects = await get_subjects_by_group(group_id)
        result = []

        for subject in subjects:
            grades = await get_student_grades(student_id, subject.id)
            grades_dict = {g.grade_type: g.score for g in grades}

            rating = await GradeService.calculate_semester_rating(student_id, subject.id)
            max_possible = await GradeService.calculate_max_possible(student_id, subject.id)

            has_exam = GradeType.EXAM in grades_dict
            status = GradeService.get_subject_status(rating, subject.type, has_exam)

            item = {
                "subject": subject,
                "grades": grades_dict,
                "rating": rating,
                "max_possible": max_possible,
                "status": status,
                "ects": GradeService.get_ects_grade(rating) if rating >= 60 else "-"
            }
            result.append(item)

        return result

    @staticmethod
    async def check_low_rating_warning(student_id: int, subject_id: int) -> tuple[bool, str]:
        """Перевірити чи потрібне попередження про низький рейтинг"""
        from src.config import GRADE_WARNING_AFTER_M1, GRADE_WARNING_AFTER_M2

        grades = await get_student_grades(student_id, subject_id)
        grades_dict = {g.grade_type: g.score for g in grades}

        # Після М1 (якщо є КР1 і М1)
        if GradeType.KR1 in grades_dict and GradeType.M1 in grades_dict:
            after_m1 = grades_dict.get(GradeType.KR1, 0) + grades_dict.get(GradeType.M1, 0)
            if after_m1 < GRADE_WARNING_AFTER_M1:
                return True, f"Після першого модуля: {after_m1} балів (мінімум {GRADE_WARNING_AFTER_M1})"

        # Після М2 (якщо є всі 4 оцінки)
        if all(gt in grades_dict for gt in [GradeType.KR1, GradeType.M1, GradeType.KR2, GradeType.M2]):
            total = sum(grades_dict.get(gt, 0) for gt in [GradeType.KR1, GradeType.M1, GradeType.KR2, GradeType.M2])
            if total < GRADE_WARNING_AFTER_M2:
                return True, f"Після другого модуля: {total} балів (мінімум {GRADE_WARNING_AFTER_M2})"

        return False, ""
