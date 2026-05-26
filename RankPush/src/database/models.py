"""
Типи даних для роботи з БД
"""
from dataclasses import dataclass
from datetime import datetime, date
from typing import Optional
from enum import Enum


class Role(str, Enum):
    STUDENT = "student"
    CURATOR = "curator"


class SubjectType(str, Enum):
    RATED = "rated"    # рейтинговий (100 балів)
    PASS = "pass"      # заліковий


class GradeType(str, Enum):
    KR1 = "kr1"
    M1 = "m1"
    KR2 = "kr2"
    M2 = "m2"
    EXAM = "exam"
    PASS_MID = "pass_mid"
    PASS_FINAL = "pass_final"


class WeekType(str, Enum):
    NUMERATOR = "numerator"      # чисельник
    DENOMINATOR = "denominator"  # знаменник


@dataclass
class User:
    telegram_id: int
    full_name: str
    group_id: Optional[int]
    role: Role
    is_confirmed: bool
    is_expelled: bool  # Відрахований (заблокований, але дані збережено)
    registered_at: datetime


@dataclass
class Group:
    id: int
    name: str
    curator_id: Optional[int]
    week_parity_at_start: WeekType
    semester_start_date: Optional[date]


@dataclass
class Subject:
    id: int
    group_id: int
    name: str
    type: SubjectType
    kr1_date: Optional[date] = None
    m1_date: Optional[date] = None
    kr2_date: Optional[date] = None
    m2_date: Optional[date] = None
    pass_mid_date: Optional[date] = None
    pass_final_date: Optional[date] = None


@dataclass
class ScheduleItem:
    id: int
    group_id: int
    week_type: WeekType
    day_of_week: int
    lesson_number: int
    subject_id: int
    classroom: Optional[str]
    subject_name: Optional[str] = None  # для зручності відображення


@dataclass
class Grade:
    id: int
    student_id: int
    subject_id: int
    grade_type: GradeType
    score: int
    recorded_by: int
    recorded_at: datetime


@dataclass
class AttendanceRecord:
    id: int
    student_id: int
    subject_id: int
    lesson_date: date
    lesson_number: int
    is_present: bool
    recorded_by: int
    recorded_at: datetime


@dataclass
class Message:
    id: int
    sender_id: int
    receiver_id: int
    text: str
    sent_at: datetime
    is_read: bool
