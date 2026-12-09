import logging
from aiogram import Router, F, types
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.types import InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database.models import User
from database.storage import StorageProtocol
from services.economy import EconomyService
from utils.donation_notifications import notify_treasurer_new_donation, notify_donor_decision
from utils.menu_user_utils import create_user_menu
from aiogram.filters import Command
from config import config

logger = logging.getLogger(__name__)
router = Router(name="u_donations")


class DonationFSM(StatesGroup):
    waiting_amount = State()
    waiting_receipt = State()


@router.callback_query(F.data == "my_balance")
async def show_my_balance(call: types.CallbackQuery, storage: StorageProtocol, user: User):
    txs = await storage.get_user_transactions(user.id, limit=5)
    lines = [f"💰 <b>Ваш баланс: {user.coins_balance} монет</b>\n"]
    if txs:
        lines.append("📜 <b>Последние операции:</b>")
        for tx in txs:
            sign = "+" if tx.amount > 0 else ""
            lines.append(f"• {sign}{tx.amount} монет — {tx.description or tx.reason}")
    else:
        lines.append("<i>Операций пока нет. Ставьте лайки/репосты в группе фонда или сообщайте о донатах!</i>")

    await call.message.answer("\n".join(lines), parse_mode="HTML")
    await call.answer()


@router.callback_query(F.data == "start_donation")
async def start_donation_flow(call: types.CallbackQuery, state: FSMContext, storage: StorageProtocol, user: User):
    kb = InlineKeyboardBuilder()
    kb.add(InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_donation"))
    await create_user_menu(
        storage=storage,
        user_tg_id=user.tg_id,
        text="💸 <b>Заявка на пожертвование</b>\n\nВведите сумму перевода в рублях (целым числом, например: <code>500</code>):",
        keyboard=kb.as_markup(),
    )
    await state.set_state(DonationFSM.waiting_amount)
    await call.answer()


@router.callback_query(F.data == "cancel_donation")
async def cancel_donation_flow(call: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await call.message.answer("❌ Создание заявки отменено.")
    await call.answer()


@router.message(DonationFSM.waiting_amount)
async def process_donation_amount(message: types.Message, state: FSMContext):
    raw = (message.text or "").strip().replace(" ", "")
    if not raw.isdigit() or int(raw) <= 0 or int(raw) > 1_000_000:
        await message.answer("❌ Введите корректную сумму в рублях (целое число от 1 до 1 000 000):")
        return

    await state.update_data(amount_rub=int(raw))
    await state.set_state(DonationFSM.waiting_receipt)
    await message.answer(
        "📎 Теперь отправьте <b>скриншот/фото чека</b> или ссылку/комментарий о переводе:"
    )


@router.message(DonationFSM.waiting_receipt)
async def process_donation_receipt(
    message: types.Message, state: FSMContext, storage: StorageProtocol, user: User
):
    data = await state.get_data()
    amount_rub = data["amount_rub"]

    if message.photo:
        receipt_ref = message.photo[-1].file_id
    elif message.document:
        receipt_ref = message.document.file_id
    else:
        receipt_ref = (message.text or "").strip()[:500] or "Без чека"

    eco = EconomyService(storage)
    donation = await eco.submit_donation(
        user_id=user.id,
        amount_rub=amount_rub,
        source_platform="tg",
        receipt_ref=receipt_ref,
    )
    await state.clear()

    await message.answer(
        f"✅ Заявка <b>#{donation.id}</b> на сумму <b>{amount_rub} ₽</b> ({donation.coins_amount} монет) отправлена казначею фонда!"
    )
    await notify_treasurer_new_donation(storage, user, donation)


@router.callback_query(F.data.startswith("don_ok:"))
async def treasurer_approve_tg(call: types.CallbackQuery, storage: StorageProtocol, user: User):
    donation_id = int(call.data.split(":")[1])
    eco = EconomyService(storage)
    try:
        res = await eco.approve_donation(donation_id=donation_id, reviewer_user_id=user.id)
    except PermissionError as e:
        await call.answer(str(e), show_alert=True)
        return
    except ValueError as e:
        await call.answer(str(e), show_alert=True)
        return

    if not res.applied:
        await call.answer("⚠️ Эта заявка уже была обработана ранее.", show_alert=True)
        return

    await call.answer("✅ Донат подтвержден!")
    await call.message.answer(f"✅ Вы подтвердили донат #{donation_id} (+{res.coins_amount} монет волонтеру).")
    await notify_donor_decision(storage, res.user_id, donation_id, approved=True, new_balance=res.new_balance)


@router.callback_query(F.data.startswith("don_no:"))
async def treasurer_reject_tg(call: types.CallbackQuery, storage: StorageProtocol, user: User):
    donation_id = int(call.data.split(":")[1])
    eco = EconomyService(storage)
    try:
        res = await eco.reject_donation(donation_id=donation_id, reviewer_user_id=user.id)
    except (PermissionError, ValueError) as e:
        await call.answer(str(e), show_alert=True)
        return

    if not res.applied:
        await call.answer("⚠️ Эта заявка уже была обработана ранее.", show_alert=True)
        return

    await call.answer("❌ Донат отклонен.")
    await call.message.answer(f"❌ Вы отклонили донат #{donation_id}.")
    await notify_donor_decision(storage, res.user_id, donation_id, approved=False)


@router.message(Command("web"))
async def get_web_login_code(message: types.Message, user: User):
    auth = getattr(config, "auth_service", None)
    if not auth:
        await message.answer("⚠️ Веб-сервер сейчас недоступен.")
        return
    code = auth.generate_one_time_code(user.id)
    await message.answer(
        f"🌐 <b>Код для входа в веб-версию 2D-платформы:</b>\n\n"
        f"<code>{code}</code>\n\n"
        f"<i>Код одноразовый и действует 5 минут.</i>"
    )
