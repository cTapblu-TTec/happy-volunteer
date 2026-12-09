import logging
from aiogram.types import InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import config
from config.config import bot
from database.models import Donation, User
from database.storage import StorageProtocol
from utils.bot_utils import safe_tg_send
from utils.messenger import send_to_user
from vk_bot.keyboards import get_vk_inline_kb

logger = logging.getLogger("donations")


async def notify_treasurer_new_donation(
    storage: StorageProtocol, donor: User, donation: Donation
) -> None:
    """Отправляет заявку на донат казначею фонда (в TG и/или VK) с кнопками проверки."""
    org = await storage.get_organization(donation.org_id)
    if not org or not org.treasurer_user_id:
        logger.warning(f"У фонда id={donation.org_id} не назначен казначей (treasurer_user_id)")
        return

    treasurer = await storage.get_user(pk=org.treasurer_user_id)
    if not treasurer or treasurer.deleted:
        return

    donor_name = donor.name or donor.tg_user_name or f"ID {donor.id}"
    text = (
        f"💸 <b>Новая заявка на донат #{donation.id}</b>\n"
        f"Фонд: {org.name}\n"
        f"Волонтер: <b>{donor_name}</b>\n"
        f"Сумма: <b>{donation.amount_rub} ₽</b> (к начислению: <b>{donation.coins_amount} монет</b>)\n"
        f"Платформа: {donation.source_platform.upper()}\n"
    )
    if donation.receipt_ref:
        text += f"Чек / ссылка: {donation.receipt_ref}\n"

    # 1. Отправка в Telegram казначею
    if treasurer.tg_id:
        kb = InlineKeyboardBuilder()
        kb.row(
            InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"don_ok:{donation.id}"),
            InlineKeyboardButton(text="❌ Отклонить", callback_data=f"don_no:{donation.id}"),
        )
        # Если чек загружен фото из TG — пробуем отправить как фото с подписью
        if donation.source_platform == "tg" and donation.receipt_ref and not donation.receipt_ref.startswith("http"):
            sent = await safe_tg_send(
                bot.send_photo(
                    chat_id=treasurer.tg_id,
                    photo=donation.receipt_ref,
                    caption=text,
                    reply_markup=kb.as_markup(),
                )
            )
            if not sent:
                await safe_tg_send(
                    bot.send_message(chat_id=treasurer.tg_id, text=text, reply_markup=kb.as_markup())
                )
        else:
            await safe_tg_send(
                bot.send_message(chat_id=treasurer.tg_id, text=text, reply_markup=kb.as_markup())
            )

    # 2. Отправка во ВКонтакте казначею (если привязан ВК)
    if treasurer.vk_id and getattr(config, "vk_api", None):
        vk_kb = get_vk_inline_kb([
            [
                ("✅ Подтвердить", {"cmd": f"don_ok:{donation.id}"}),
                ("❌ Отклонить", {"cmd": f"don_no:{donation.id}"}),
            ]
        ])
        from utils.messenger import strip_html
        try:
            await config.vk_api.messages.send(
                user_id=treasurer.vk_id,
                message=strip_html(text),
                random_id=0,
                keyboard=vk_kb,
            )
        except Exception as e:
            logger.error(f"Не удалось отправить заявку казначею в ВК: {e}")


async def notify_donor_decision(
    storage: StorageProtocol, donor_id: int, donation_id: int, approved: bool, new_balance: int | None = None
) -> None:
    """Уведомляет волонтера о решении казначея."""
    donor = await storage.get_user(pk=donor_id)
    if not donor:
        return
    if approved:
        msg = (
            f"✅ Ваш донат <b>#{donation_id}</b> подтвержден казначеем!\n"
            f"Текущий баланс: <b>{new_balance}</b> монет."
        )
    else:
        msg = f"❌ Заявка на донат <b>#{donation_id}</b> отклонена казначеем. Уточните детали у координатора."
    await send_to_user(donor, msg)

