"""
Фільтри для обробників
"""
from aiogram.types import Message, CallbackQuery
from src.database.queries import get_user
from src.database.models import Role


async def confirmed_user_filter(message: Message) -> bool:
    """Фільтр: тільки підтверджені користувачі"""
    user = await get_user(message.from_user.id)
    return user is not None and user.is_confirmed


async def curator_filter(message: Message) -> bool:
    """Фільтр: тільки куратори"""
    user = await get_user(message.from_user.id)
    return user is not None and user.is_confirmed and user.role == Role.CURATOR


# Фільтри для callback
async def confirmed_user_callback_filter(callback: CallbackQuery) -> bool:
    """Фільтр: тільки підтверджені користувачі (для callback)"""
    user = await get_user(callback.from_user.id)
    return user is not None and user.is_confirmed


async def curator_callback_filter(callback: CallbackQuery) -> bool:
    """Фільтр: тільки куратори (для callback)"""
    user = await get_user(callback.from_user.id)
    return user is not None and user.is_confirmed and user.role == Role.CURATOR
