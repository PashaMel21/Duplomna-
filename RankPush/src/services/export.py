"""
Експорт журналу в файли для друку
Підтримує Excel (.xlsx) формат
"""
import io
from datetime import date, datetime
from typing import Optional

from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
from openpyxl.utils import get_column_letter

from src.database.queries import (
    get_group,
    get_students_by_group,
    get_subjects_by_group,
    get_student_grades,
    get_student_attendance,
    get_conducted_lessons_count,
    get_student_absences_count,
)
from src.database.models import SubjectType, GradeType


# Стилі для Excel
HEADER_FONT = Font(bold=True, size=11)
HEADER_FILL = PatternFill(start_color="DAEEF3", end_color="DAEEF3", fill_type="solid")
TITLE_FONT = Font(bold=True, size=14)
THIN_BORDER = Border(
    left=Side(style='thin'),
    right=Side(style='thin'),
    top=Side(style='thin'),
    bottom=Side(style='thin')
)
CENTER_ALIGN = Alignment(horizontal='center', vertical='center', wrap_text=True)
LEFT_ALIGN = Alignment(horizontal='left', vertical='center')

# Кольори для оцінок
GRADE_COLORS = {
    'excellent': PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid"),  # зелений
    'good': PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid"),       # жовтий
    'poor': PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid"),       # червоний
}


def get_grade_color(score: int, max_score: int) -> Optional[PatternFill]:
    """Повертає колір залежно від відсотка оцінки"""
    if max_score == 0:
        return None
    percent = (score / max_score) * 100
    if percent >= 85:
        return GRADE_COLORS['excellent']
    elif percent >= 60:
        return GRADE_COLORS['good']
    else:
        return GRADE_COLORS['poor']


def get_ects_grade(total: int) -> str:
    """Конвертує бали в ECTS оцінку"""
    if total >= 90:
        return "A"
    elif total >= 82:
        return "B"
    elif total >= 75:
        return "C"
    elif total >= 67:
        return "D"
    elif total >= 60:
        return "E"
    else:
        return "F"


async def export_grades_journal(group_id: int) -> io.BytesIO:
    """
    Експортує журнал оцінок групи в Excel
    Повертає BytesIO з .xlsx файлом
    """
    group = await get_group(group_id)
    students = await get_students_by_group(group_id)
    subjects = await get_subjects_by_group(group_id)

    # Розділяємо предмети на рейтингові та залікові
    rated_subjects = [s for s in subjects if s.type == SubjectType.RATED]
    pass_subjects = [s for s in subjects if s.type == SubjectType.PASS]

    wb = Workbook()
    ws = wb.active
    ws.title = "Оцінки"

    # Заголовок
    ws.merge_cells('A1:M1')
    ws['A1'] = f"Журнал оцінок групи {group.name}"
    ws['A1'].font = TITLE_FONT
    ws['A1'].alignment = CENTER_ALIGN

    ws.merge_cells('A2:M2')
    ws['A2'] = f"Станом на {datetime.now().strftime('%d.%m.%Y %H:%M')}"
    ws['A2'].alignment = CENTER_ALIGN

    # === РЕЙТИНГОВІ ПРЕДМЕТИ ===
    if rated_subjects:
        row = 4
        ws.merge_cells(f'A{row}:M{row}')
        ws[f'A{row}'] = "РЕЙТИНГОВІ ПРЕДМЕТИ (100 балів)"
        ws[f'A{row}'].font = Font(bold=True, size=12)
        ws[f'A{row}'].fill = PatternFill(start_color="B4C6E7", end_color="B4C6E7", fill_type="solid")
        row += 2

        for subject in rated_subjects:
            # Назва предмету
            ws.merge_cells(f'A{row}:H{row}')
            ws[f'A{row}'] = subject.name
            ws[f'A{row}'].font = Font(bold=True, size=11)
            row += 1

            # Заголовок таблиці
            headers = ["№", "ПІБ студента", "КР1 (20)", "М1 (30)", "КР2 (20)", "М2 (30)", "Сума", "ECTS"]
            for col, header in enumerate(headers, 1):
                cell = ws.cell(row=row, column=col, value=header)
                cell.font = HEADER_FONT
                cell.fill = HEADER_FILL
                cell.border = THIN_BORDER
                cell.alignment = CENTER_ALIGN
            row += 1

            # Дані студентів
            for idx, student in enumerate(students, 1):
                grades = await get_student_grades(student.telegram_id, subject.id)
                grades_dict = {g.grade_type: g.score for g in grades}

                kr1 = grades_dict.get(GradeType.KR1, 0)
                m1 = grades_dict.get(GradeType.M1, 0)
                kr2 = grades_dict.get(GradeType.KR2, 0)
                m2 = grades_dict.get(GradeType.M2, 0)
                total = kr1 + m1 + kr2 + m2

                row_data = [idx, student.full_name, kr1, m1, kr2, m2, total, get_ects_grade(total)]

                for col, value in enumerate(row_data, 1):
                    cell = ws.cell(row=row, column=col, value=value)
                    cell.border = THIN_BORDER

                    if col == 2:
                        cell.alignment = LEFT_ALIGN
                    else:
                        cell.alignment = CENTER_ALIGN

                    # Кольорове виділення оцінок
                    if col == 3 and kr1 > 0:
                        cell.fill = get_grade_color(kr1, 20) or PatternFill()
                    elif col == 4 and m1 > 0:
                        cell.fill = get_grade_color(m1, 30) or PatternFill()
                    elif col == 5 and kr2 > 0:
                        cell.fill = get_grade_color(kr2, 20) or PatternFill()
                    elif col == 6 and m2 > 0:
                        cell.fill = get_grade_color(m2, 30) or PatternFill()
                    elif col == 7:
                        cell.fill = get_grade_color(total, 100) or PatternFill()
                        cell.font = Font(bold=True)

                row += 1

            row += 1  # Пустий рядок між предметами

    # === ЗАЛІКОВІ ПРЕДМЕТИ ===
    if pass_subjects:
        row += 1
        ws.merge_cells(f'A{row}:F{row}')
        ws[f'A{row}'] = "ЗАЛІКОВІ ПРЕДМЕТИ (100 балів)"
        ws[f'A{row}'].font = Font(bold=True, size=12)
        ws[f'A{row}'].fill = PatternFill(start_color="B4C6E7", end_color="B4C6E7", fill_type="solid")
        row += 2

        for subject in pass_subjects:
            # Назва предмету
            ws.merge_cells(f'A{row}:F{row}')
            ws[f'A{row}'] = subject.name
            ws[f'A{row}'].font = Font(bold=True, size=11)
            row += 1

            # Заголовок таблиці
            headers = ["№", "ПІБ студента", "Проміжна (40)", "Підсумкова (60)", "Сума", "Залік"]
            for col, header in enumerate(headers, 1):
                cell = ws.cell(row=row, column=col, value=header)
                cell.font = HEADER_FONT
                cell.fill = HEADER_FILL
                cell.border = THIN_BORDER
                cell.alignment = CENTER_ALIGN
            row += 1

            # Дані студентів
            for idx, student in enumerate(students, 1):
                grades = await get_student_grades(student.telegram_id, subject.id)
                grades_dict = {g.grade_type: g.score for g in grades}

                pass_mid = grades_dict.get(GradeType.PASS_MID, 0)
                pass_final = grades_dict.get(GradeType.PASS_FINAL, 0)
                total = pass_mid + pass_final
                passed = "Зарах." if total >= 60 else "Не зарах."

                row_data = [idx, student.full_name, pass_mid, pass_final, total, passed]

                for col, value in enumerate(row_data, 1):
                    cell = ws.cell(row=row, column=col, value=value)
                    cell.border = THIN_BORDER

                    if col == 2:
                        cell.alignment = LEFT_ALIGN
                    else:
                        cell.alignment = CENTER_ALIGN

                    # Кольорове виділення
                    if col == 3 and pass_mid > 0:
                        cell.fill = get_grade_color(pass_mid, 40) or PatternFill()
                    elif col == 4 and pass_final > 0:
                        cell.fill = get_grade_color(pass_final, 60) or PatternFill()
                    elif col == 5:
                        cell.fill = get_grade_color(total, 100) or PatternFill()
                        cell.font = Font(bold=True)
                    elif col == 6:
                        if total >= 60:
                            cell.fill = GRADE_COLORS['excellent']
                        else:
                            cell.fill = GRADE_COLORS['poor']

                row += 1

            row += 1

    # Налаштування ширини стовпців
    ws.column_dimensions['A'].width = 5
    ws.column_dimensions['B'].width = 35
    for col in range(3, 10):
        ws.column_dimensions[get_column_letter(col)].width = 12

    # === АРКУШ ВІДВІДУВАНОСТІ ===
    ws_att = wb.create_sheet("Відвідуваність")

    # Заголовок
    ws_att.merge_cells('A1:K1')
    ws_att['A1'] = f"Відвідуваність групи {group.name}"
    ws_att['A1'].font = TITLE_FONT
    ws_att['A1'].alignment = CENTER_ALIGN

    ws_att.merge_cells('A2:K2')
    ws_att['A2'] = f"Станом на {datetime.now().strftime('%d.%m.%Y %H:%M')}"
    ws_att['A2'].alignment = CENTER_ALIGN

    row = 4

    # Заголовок таблиці
    headers = ["№", "ПІБ студента"]
    for subject in subjects:
        headers.append(subject.name[:15])  # Скорочуємо назву предмету
    headers.append("Всього пропусків")
    headers.append("% пропусків")

    for col, header in enumerate(headers, 1):
        cell = ws_att.cell(row=row, column=col, value=header)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.border = THIN_BORDER
        cell.alignment = CENTER_ALIGN
    row += 1

    # Дані студентів
    for idx, student in enumerate(students, 1):
        total_absences = 0
        total_conducted = 0
        row_data = [idx, student.full_name]

        for subject in subjects:
            absences = await get_student_absences_count(student.telegram_id, subject.id)
            conducted = await get_conducted_lessons_count(group_id, subject.id)
            total_absences += absences
            total_conducted += conducted
            row_data.append(f"{absences}/{conducted}" if conducted > 0 else "-")

        # Загальна статистика
        row_data.append(total_absences)
        percent = round((total_absences / total_conducted) * 100, 1) if total_conducted > 0 else 0
        row_data.append(f"{percent}%")

        for col, value in enumerate(row_data, 1):
            cell = ws_att.cell(row=row, column=col, value=value)
            cell.border = THIN_BORDER

            if col == 2:
                cell.alignment = LEFT_ALIGN
            else:
                cell.alignment = CENTER_ALIGN

            # Кольорове виділення відсотка пропусків
            if col == len(row_data):
                if percent >= 40:
                    cell.fill = GRADE_COLORS['poor']
                    cell.font = Font(bold=True, color="9C0006")
                elif percent >= 30:
                    cell.fill = PatternFill(start_color="FFCC00", end_color="FFCC00", fill_type="solid")
                    cell.font = Font(bold=True)
                elif percent >= 20:
                    cell.fill = GRADE_COLORS['good']

        row += 1

    # Налаштування ширини стовпців
    ws_att.column_dimensions['A'].width = 5
    ws_att.column_dimensions['B'].width = 35
    for col in range(3, len(headers) + 1):
        ws_att.column_dimensions[get_column_letter(col)].width = 14

    # === АРКУШ ЗВЕДЕНА ТАБЛИЦЯ ===
    ws_summary = wb.create_sheet("Зведена таблиця")

    ws_summary.merge_cells('A1:N1')
    ws_summary['A1'] = f"Зведена таблиця успішності групи {group.name}"
    ws_summary['A1'].font = TITLE_FONT
    ws_summary['A1'].alignment = CENTER_ALIGN

    ws_summary.merge_cells('A2:N2')
    ws_summary['A2'] = f"Станом на {datetime.now().strftime('%d.%m.%Y %H:%M')}"
    ws_summary['A2'].alignment = CENTER_ALIGN

    row = 4

    # Заголовки
    headers = ["№", "ПІБ студента"]
    for subject in subjects:
        headers.append(subject.name[:12])
    headers.extend(["Середній бал", "% пропусків", "Статус"])

    for col, header in enumerate(headers, 1):
        cell = ws_summary.cell(row=row, column=col, value=header)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.border = THIN_BORDER
        cell.alignment = CENTER_ALIGN
    row += 1

    # Дані студентів
    for idx, student in enumerate(students, 1):
        row_data = [idx, student.full_name]
        totals = []
        total_absences = 0
        total_conducted = 0

        for subject in subjects:
            grades = await get_student_grades(student.telegram_id, subject.id)
            grades_dict = {g.grade_type: g.score for g in grades}

            if subject.type == SubjectType.RATED:
                total = (
                    grades_dict.get(GradeType.KR1, 0) +
                    grades_dict.get(GradeType.M1, 0) +
                    grades_dict.get(GradeType.KR2, 0) +
                    grades_dict.get(GradeType.M2, 0)
                )
            else:
                total = (
                    grades_dict.get(GradeType.PASS_MID, 0) +
                    grades_dict.get(GradeType.PASS_FINAL, 0)
                )

            row_data.append(total)
            totals.append(total)

            absences = await get_student_absences_count(student.telegram_id, subject.id)
            conducted = await get_conducted_lessons_count(group_id, subject.id)
            total_absences += absences
            total_conducted += conducted

        # Середній бал
        avg = round(sum(totals) / len(totals), 1) if totals else 0
        row_data.append(avg)

        # % пропусків
        percent = round((total_absences / total_conducted) * 100, 1) if total_conducted > 0 else 0
        row_data.append(f"{percent}%")

        # Статус
        failed_subjects = sum(1 for t in totals if t < 60)
        if failed_subjects == 0 and percent < 20:
            status = "✓ Норма"
        elif failed_subjects > 0 or percent >= 30:
            status = "⚠ Увага"
        else:
            status = "– Допустимо"
        row_data.append(status)

        for col, value in enumerate(row_data, 1):
            cell = ws_summary.cell(row=row, column=col, value=value)
            cell.border = THIN_BORDER

            if col == 2:
                cell.alignment = LEFT_ALIGN
            else:
                cell.alignment = CENTER_ALIGN

            # Кольорове виділення
            if 2 < col <= len(subjects) + 2:
                if value >= 60:
                    cell.fill = GRADE_COLORS['excellent'] if value >= 85 else GRADE_COLORS['good']
                elif value > 0:
                    cell.fill = GRADE_COLORS['poor']
            elif col == len(row_data):  # Статус
                if "Норма" in str(value):
                    cell.fill = GRADE_COLORS['excellent']
                elif "Увага" in str(value):
                    cell.fill = GRADE_COLORS['poor']
                else:
                    cell.fill = GRADE_COLORS['good']

        row += 1

    # Налаштування ширини стовпців
    ws_summary.column_dimensions['A'].width = 5
    ws_summary.column_dimensions['B'].width = 35
    for col in range(3, len(headers) + 1):
        ws_summary.column_dimensions[get_column_letter(col)].width = 12

    # Зберігаємо в BytesIO
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    return output


async def export_student_report(student_id: int, group_id: int) -> io.BytesIO:
    """
    Експортує індивідуальний звіт студента
    """
    from src.database.queries import get_user

    group = await get_group(group_id)
    student = await get_user(student_id)
    subjects = await get_subjects_by_group(group_id)

    wb = Workbook()
    ws = wb.active
    ws.title = "Мої оцінки"

    # Заголовок
    ws.merge_cells('A1:F1')
    ws['A1'] = f"Індивідуальний звіт — {student.full_name}"
    ws['A1'].font = TITLE_FONT
    ws['A1'].alignment = CENTER_ALIGN

    ws.merge_cells('A2:F2')
    ws['A2'] = f"Група: {group.name} | Дата: {datetime.now().strftime('%d.%m.%Y')}"
    ws['A2'].alignment = CENTER_ALIGN

    row = 4

    # Заголовки
    headers = ["Предмет", "Тип", "Набрано", "Макс.", "ECTS", "Пропуски"]
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=row, column=col, value=header)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.border = THIN_BORDER
        cell.alignment = CENTER_ALIGN
    row += 1

    # Дані по предметах
    for subject in subjects:
        grades = await get_student_grades(student_id, subject.id)
        grades_dict = {g.grade_type: g.score for g in grades}

        if subject.type == SubjectType.RATED:
            total = (
                grades_dict.get(GradeType.KR1, 0) +
                grades_dict.get(GradeType.M1, 0) +
                grades_dict.get(GradeType.KR2, 0) +
                grades_dict.get(GradeType.M2, 0)
            )
            max_score = 100
            subject_type = "Рейтинговий"
        else:
            total = (
                grades_dict.get(GradeType.PASS_MID, 0) +
                grades_dict.get(GradeType.PASS_FINAL, 0)
            )
            max_score = 100
            subject_type = "Заліковий"

        absences = await get_student_absences_count(student_id, subject.id)
        conducted = await get_conducted_lessons_count(group_id, subject.id)

        row_data = [
            subject.name,
            subject_type,
            total,
            max_score,
            get_ects_grade(total),
            f"{absences}/{conducted}" if conducted > 0 else "-"
        ]

        for col, value in enumerate(row_data, 1):
            cell = ws.cell(row=row, column=col, value=value)
            cell.border = THIN_BORDER
            cell.alignment = LEFT_ALIGN if col == 1 else CENTER_ALIGN

            if col == 3:
                cell.fill = get_grade_color(total, max_score) or PatternFill()

        row += 1

    # Ширина стовпців
    ws.column_dimensions['A'].width = 30
    ws.column_dimensions['B'].width = 12
    ws.column_dimensions['C'].width = 10
    ws.column_dimensions['D'].width = 8
    ws.column_dimensions['E'].width = 8
    ws.column_dimensions['F'].width = 12

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    return output
