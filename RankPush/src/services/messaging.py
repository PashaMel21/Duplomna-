"""
Сервіс повідомлень з підтримкою DEV_MODE
"""
import logging
from aiogram import Bot
from src.config import DEV_MODE, DEV_USER_ID
from src.database.queries import (
    send_message as db_send_message, get_user, get_students_by_group
)
from src.database.models import Role

logger = logging.getLogger(__name__)


class MessagingService:
    """Сервіс для відправки повідомлень з підтримкою DEV_MODE"""

    @staticmethod
    async def get_dev_sender_id(real_user_id: int, role: Role, group_id: int) -> int:
        """
        В DEV_MODE повертає ID відправника залежно від ролі:
        - CURATOR → реальний ID куратора
        - STUDENT → ID першого демо-студента
        """
        if not DEV_MODE:
            return real_user_id

        if role == Role.CURATOR:
            return real_user_id

        # Для студента — беремо першого демо-студента
        students = await get_students_by_group(group_id)
        demo_students = [s for s in students if s.telegram_id != real_user_id]

        if demo_students:
            return demo_students[0].telegram_id

        return real_user_id

    @staticmethod
    async def send_to_user(
        bot: Bot,
        recipient_id: int,
        text: str,
        sender_id: int = None,
        sender_role: Role = None,
        group_id: int = None,
        save_to_db: bool = True
    ) -> bool:
        """
        Відправити повідомлення користувачу.

        В DEV_MODE:
        - Відправляє на DEV_USER_ID
        - Зберігає в БД з правильним sender_id по ролі
        """
        # В DEV_MODE підміняємо sender_id на демо-користувача
        if DEV_MODE and sender_id and sender_role and group_id:
            db_sender_id = await MessagingService.get_dev_sender_id(
                sender_id, sender_role, group_id
            )
        else:
            db_sender_id = sender_id

        # Зберігаємо в БД
        if save_to_db and db_sender_id:
            await db_send_message(db_sender_id, recipient_id, text)
            logger.info(f"DB: збережено від {db_sender_id} до {recipient_id}")

        # Визначаємо куди реально відправляти
        if DEV_MODE and DEV_USER_ID:
            actual_recipient = DEV_USER_ID
            recipient_user = await get_user(recipient_id)
            recipient_name = recipient_user.full_name if recipient_user else f"ID:{recipient_id}"
            dev_text = f"📬 [DEV] Для: {recipient_name}\n{'─' * 20}\n{text}"
        else:
            actual_recipient = recipient_id
            dev_text = text

        # Відправляємо
        try:
            await bot.send_message(actual_recipient, dev_text)
            logger.info(f"✅ Надіслано до {actual_recipient}")
            return True
        except Exception as e:
            logger.error(f"❌ Помилка: {e}")
            return False

    @staticmethod
    async def send_broadcast(
        bot: Bot,
        sender_id: int,
        sender_role: Role,
        group_id: int,
        recipients: list,
        text: str,
        save_to_db: bool = True
    ) -> tuple[int, list[str]]:
        """Розсилка повідомлення багатьом користувачам."""
        sent = 0
        failed_names = []

        for recipient in recipients:
            success = await MessagingService.send_to_user(
                bot=bot,
                recipient_id=recipient.telegram_id,
                text=text,
                sender_id=sender_id,
                sender_role=sender_role,
                group_id=group_id,
                save_to_db=save_to_db
            )
            if success:
                sent += 1
            else:
                failed_names.append(recipient.full_name)

        return sent, failed_names
