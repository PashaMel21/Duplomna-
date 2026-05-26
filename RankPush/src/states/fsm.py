"""
FSM стани для багатокрокових діалогів
"""
from aiogram.fsm.state import State, StatesGroup


class RegistrationStates(StatesGroup):
    """Стани реєстрації нового користувача"""
    waiting_full_name = State()
    waiting_group_name = State()
    confirm_data = State()


class ScheduleInputStates(StatesGroup):
    """Стани введення розкладу (для старости)"""
    select_week_type = State()
    select_day = State()
    input_lesson = State()  # номер пари, предмет, аудиторія
    confirm_day = State()
    confirm_all = State()


class SubjectInputStates(StatesGroup):
    """Стани додавання предмету (для куратора)"""
    input_name = State()
    select_type = State()
    input_kr1_date = State()
    input_m1_date = State()
    input_kr2_date = State()
    input_m2_date = State()
    input_pass_mid_date = State()
    input_pass_final_date = State()
    confirm_subject = State()


class GradeInputStates(StatesGroup):
    """Стани виставлення оцінки (для старости)"""
    select_subject = State()
    select_grade_type = State()
    select_student = State()
    input_score = State()
    confirm_grade = State()


class AttendanceStates(StatesGroup):
    """Стани фіксації відвідуваності (для старости)"""
    select_date = State()
    select_subject = State()
    select_lesson_number = State()
    mark_students = State()  # послідовно відмічаємо студентів
    confirm_attendance = State()


class MessageStates(StatesGroup):
    """Стани надсилання повідомлень"""
    input_message = State()  # для студента → куратору
    select_student = State()  # для куратора → вибір студента
    input_dm_message = State()  # для куратора → текст повідомлення


class BroadcastStates(StatesGroup):
    """Стани розсилки (для куратора)"""
    input_message = State()
    confirm_broadcast = State()


class GroupSettingsStates(StatesGroup):
    """Стани налаштування групи"""
    input_semester_start = State()
    select_week_parity = State()


class ConfirmUserStates(StatesGroup):
    """Стани підтвердження користувача (для куратора)"""
    select_user = State()
    confirm_action = State()


class StudentManagementStates(StatesGroup):
    """Стани управління студентами (для куратора)"""
    select_student = State()
    view_profile = State()
    edit_name = State()
    confirm_expel = State()
    confirm_reinstate = State()


class SubjectManagementStates(StatesGroup):
    """Стани управління предметами (для куратора)"""
    select_subject = State()
    select_action = State()
    edit_name = State()
    edit_date = State()
    confirm_delete = State()


class ScheduleManagementStates(StatesGroup):
    """Стани управління розкладом (для куратора)"""
    select_week_type = State()
    select_day = State()
    view_day = State()
    add_lesson = State()
    select_subject = State()
    input_classroom = State()
    confirm_delete = State()


class AddStudentStates(StatesGroup):
    """Стани ручного додавання студента куратором"""
    input_name = State()
    confirm = State()
