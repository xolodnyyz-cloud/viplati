import asyncio
import logging
import os
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

# --- БЕЗОПАСНЫЕ НАСТРОЙКИ ---
# ВСТАВЬ СЮДА НОВЫЕ ТОКЕНЫ (после revoke в BotFather)
BOT_TOKEN = "9105634804:AAEV6zkGtg-EZWfG-EvRdoRD3hqNsMsJZxs"
ADMIN_ID = 8487243203  # Твой Telegram ID
PAYMENT_CURRENCY = "Stars" # Или "GRAM"

# --- ИНИЦИАЛИЗАЦИЯ ---
logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()
router = Router()

# --- БАЗА ДАННЫХ (В ПАМЯТИ) ---
# В реальном проекте используй SQLite
users_db = {} 
withdraw_requests = {} # {req_id: {user_id, amount, proof_link, status}}

# --- СОСТОЯНИЯ ---
class WithdrawForm(StatesGroup):
    amount = State()
    proof = State()

# ==========================================
#               ЮЗЕР-ЧАСТЬ
# ==========================================

@router.message(CommandStart())
async def user_start(message: Message, state: FSMContext):
    await state.clear()
    # Инициализация юзера
    if message.from_user.id not in users_db:
        users_db[message.from_user.id] = {
            "username": message.from_user.username or "нет_юзернейма",
            "balance": 0.0,
            "pending_withdraw": 0.0
        }
    
    text = (
        f"Привет, <b>{message.from_user.first_name}</b>! 👋\n"
        f"Это бот для выплат в команде <b>Markov</b>.\n\n"
        f"💰 <b>Твой баланс:</b> {users_db[message.from_user.id]['balance']} {PAYMENT_CURRENCY}\n\n"
        f"Чтобы вывести средства, нажми кнопку ниже."
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💸 Вывести средства", callback_data="start_withdraw")]
    ])
    await message.answer(text, reply_markup=kb)

@router.callback_query(F.data == "start_withdraw")
async def withdraw_start(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "💸 <b>Введите сумму для вывода:</b>\n"
        f"Ваш баланс: {users_db[callback.from_user.id]['balance']} {PAYMENT_CURRENCY}\n\n"
        "Отправьте число (например, 10)."
    )
    await state.set_state(WithdrawForm.amount)
    await callback.answer()

@router.message(WithdrawForm.amount)
async def withdraw_amount(message: Message, state: FSMContext):
    try:
        amount = float(message.text.replace(',', '.'))
        if amount <= 0:
            raise ValueError
    except ValueError:
        return await message.answer("❌ Пожалуйста, введите корректное число (например, 10 или 10.5).")
    
    user_id = message.from_user.id
    if amount > users_db[user_id]['balance']:
        return await message.answer(f"❌ Недостаточно средств. Ваш баланс: {users_db[user_id]['balance']} {PAYMENT_CURRENCY}")
    
    await state.update_data(amount=amount)
    await message.answer(
        "📸 <b>Отправьте скриншот/пруф</b> скама (ссылку на NFT или скриншот маркета) и укажите цену, за которую вы его продали."
    )
    await state.set_state(WithdrawForm.proof)

@router.message(WithdrawForm.proof)
async def withdraw_proof(message: Message, state: FSMContext):
    data = await state.get_data()
    amount = data['amount']
    user_id = message.from_user.id
    username = users_db[user_id]['username']
    
    # Сохраняем пруф
    proof_text = message.text or "Скриншот (фото)"
    proof_photo_id = message.photo[-1].file_id if message.photo else None
    
    # Создаем заявку
    req_id = str(len(withdraw_requests) + 1)
    withdraw_requests[req_id] = {
        "user_id": user_id,
        "amount": amount,
        "proof": proof_text,
        "photo_id": proof_photo_id,
        "status": "pending"
    }
    
    # Списываем с баланса юзера (чтобы не вывел дважды)
    users_db[user_id]['balance'] -= amount
    users_db[user_id]['pending_withdraw'] += amount
    
    # Отправляем админу
    admin_text = (
        f"🔔 <b>ЗАЯВКА НА ВЫПЛАТУ!</b>\n\n"
        f"👤 <b>Юзер:</b> @{username} (<code>{user_id}</code>)\n"
        f"💰 <b>Сумма:</b> {amount} {PAYMENT_CURRENCY}\n"
        f"📊 <b>Твоя комиссия (10%):</b> {amount * 0.1} {PAYMENT_CURRENCY}\n"
        f"💸 <b>К выплате юзеру (90%):</b> {amount * 0.9} {PAYMENT_CURRENCY}\n\n"
        f"📝 <b>Пруф/Инфо:</b> {proof_text}"
    )
    
    admin_kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ ВЫПЛАТИТЬ", callback_data=f"pay_accept_{req_id}"),
            InlineKeyboardButton(text="❌ ОТКЛОНИТЬ", callback_data=f"pay_reject_{req_id}")
        ]
    ])
    
    # Если пруф — фото, отправляем с фото, иначе текстом
    if proof_photo_id:
        await bot.send_photo(ADMIN_ID, photo=proof_photo_id, caption=admin_text, reply_markup=admin_kb)
    else:
        await bot.send_message(ADMIN_ID, text=admin_text, reply_markup=admin_kb)
    
    await message.answer(
        "✅ <b>Заявка отправлена на проверку!</b>\n"
        "Ожидайте, администратор рассмотрит её в ближайшее время."
    )
    await state.clear()

# ==========================================
#               АДМИН-ЧАСТЬ
# ==========================================

@router.callback_query(F.data.startswith("pay_accept_"))
async def accept_payment(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID: return
    req_id = callback.data.split("_")[2]
    req = withdraw_requests.get(req_id)
    
    if not req or req['status'] != 'pending':
        return await callback.answer("Ошибка: заявка не найдена или уже обработана.", show_alert=True)
    
    req['status'] = 'accepted'
    user_id = req['user_id']
    amount_to_pay = req['amount'] * 0.9 # 90% юзеру
    commission = req['amount'] * 0.1    # 10% тебе
    
    # Обновляем баланс юзера (pending убираем)
    users_db[user_id]['pending_withdraw'] -= req['amount']
    
    # Уведомляем юзера
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🌟 Получить Stars", callback_data="get_stars")] # Или ссылка на твой кошелек
    ])
    await bot.send_message(
        user_id,
        f"🎉 <b>Выплата одобрена!</b>\n\n"
        f"Вам начислено: <b>{amount_to_pay} {PAYMENT_CURRENCY}</b>\n"
        f"Комиссия команды (10%): {commission} {PAYMENT_CURRENCY}\n\n"
        f"Свяжитесь с админом для получения: @{callback.from_user.username or ADMIN_ID}",
        reply_markup=kb
    )
    
    # Обновляем сообщение у админа
    if callback.message.caption:
        await callback.message.edit_caption(caption=callback.message.caption + f"\n\n✅ <b>ВЫПЛАЧЕНО</b>")
    else:
        await callback.message.edit_text(callback.message.text + f"\n\n✅ <b>ВЫПЛАЧЕНО</b>")
    
    await callback.answer("Выплата подтверждена!")

@router.callback_query(F.data.startswith("pay_reject_"))
async def reject_payment(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID: return
    req_id = callback.data.split("_")[2]
    req = withdraw_requests.get(req_id)
    
    if not req or req['status'] != 'pending':
        return await callback.answer("Ошибка: заявка не найдена.", show_alert=True)
    
    req['status'] = 'rejected'
    user_id = req['user_id']
    
    # Возвращаем баланс юзеру
    users_db[user_id]['balance'] += req['amount']
    users_db[user_id]['pending_withdraw'] -= req['amount']
    
    await bot.send_message(
        user_id,
        f"❌ <b>Выплата отклонена.</b>\n\n"
        f"Причина: администратор не подтвердил ваш пруф.\n"
        f"Сумма <b>{req['amount']} {PAYMENT_CURRENCY}</b> возвращена на ваш баланс."
    )
    
    if callback.message.caption:
        await callback.message.edit_caption(caption=callback.message.caption + f"\n\n❌ <b>ОТКЛОНЕНО</b>")
    else:
        await callback.message.edit_text(callback.message.text + f"\n\n❌ <b>ОТКЛОНЕНО</b>")
    
    await callback.answer("Выплата отклонена.")

# --- АДМИН-КОМАНДА ДЛЯ НАЧИСЛЕНИЯ БАЛАНСА ---
@router.message(Command("add"))
async def add_balance(message: Message):
    if message.from_user.id != ADMIN_ID: return
    # Использование: /add @username 100
    try:
        parts = message.text.split()
        if len(parts) != 3:
            raise ValueError
        username = parts[1].replace("@", "")
        amount = float(parts[2])
        
        # Ищем юзера по нику
        found_user_id = None
        for uid, data in users_db.items():
            if data['username'].lower() == username.lower():
                found_user_id = uid
                break
        
        if not found_user_id:
            return await message.answer("❌ Юзер с таким ником не найден в базе.")
        
        users_db[found_user_id]['balance'] += amount
        await message.answer(f"✅ Юзеру @{username} начислено {amount} {PAYMENT_CURRENCY}.")
        
        # Уведомляем юзера
        try:
            await bot.send_message(found_user_id, f"💰 Вам начислен баланс: <b>{amount} {PAYMENT_CURRENCY}</b>!")
        except:
            pass
            
    except Exception:
        await message.answer("❌ Ошибка. Используй: `/add @username сумма`")

# ==========================================
#               ЗАПУСК
# ==========================================

async def main():
    dp.include_router(router)
    print("Бот для выплат запущен...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())