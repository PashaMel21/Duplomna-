from aiogram import Router

from .common import router as common_router
from .student import router as student_router
from .curator import router as curator_router


def get_all_routers() -> list[Router]:
    """Отримати всі роутери

    Порядок важливий! Ролі з більшими правами реєструються першими,
    щоб їхні фільтри спрацьовували раніше.
    """
    return [
        common_router,    # /start, /cancel, реєстрація
        curator_router,   # куратор (найвищі права)
        student_router,   # студент (базові права)
    ]
