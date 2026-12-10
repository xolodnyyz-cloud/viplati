import asyncio
import logging
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

# --- НАСТРОЙКИ ---
BOT_TOKEN = "9105634804:AAEV6zkGtg-EZWfG-EvRdoRD3hqNsMsJZxs"  # СМЕНИ В BOTFATHER (/revoke)
ADMIN_ID = 8487243203
CURRENCY = "Stars"

# --- КАРТИНКА ---
PHOTO = "https://i.imgur.com/oZFZOj8.jpeg"  # Твоя новая картинка

# --- ИНИЦИАЛИЗАЦИЯ ---
logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()
router = Router()

# --- БАЗА ДАННЫХ ---
users_db = {} 
requests_db = {} 

# --- СОСТОЯНИЯ ---
class AppForm(StatesGroup):
    photo_transfer = State()
    nft_link = State()
    photo_market = State()
    price = State()

class WithdrawForm(StatesGroup):
    amount = State()
    wallet_stars = State()
    wallet_sbp = State()

# ==========================================
#               ЮЗЕР-ЧАСТЬ
# ==========================================

@router.message(CommandStart())
async def user_start(message: Message, state: FSMContext):
    await state.clear()
    
    if message.from_user.id not in users_db:
        users_db[message.from_user.id] = {
            "username": message.from_user.username or "нет_юзернейма",
            "balance": 0.0
        }
    
    u = users_db[message.from_user.id]
    text = (
        f"Привет, <b>{message.from_user.first_name}</b>! 👋\n"
        f"Это бот для выплат в команде <b>Markov</b>.\n\n"
        f"💰 <b>Твой баланс:</b> {u['balance']} {CURRENCY}\n\n"
        f"Выбери действие:"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📝 Подать заявку", callback_data="new_app")],
        [InlineKeyboardButton(text="💸 Вывести средства", callback_data="withdraw")]
    ])
    try:
        await message.answer_photo(photo=PHOTO, caption=text, reply_markup=kb)
    except Exception as e:
        logging.error(f"Ошибка с картинкой: {e}")
        await message.answer(text, reply_markup=kb)

@router.callback_query(F.data == "new_app")
async def new_app(callback: CallbackQuery, state: FSMContext):
    text = "📸 Отправьте скриншот о том, что мамонт передал <b>мне</b> NFT."
    await callback.message.delete()
    try:
        await callback.message.answer_photo(photo=PHOTO, caption=text)
    except Exception:
        await callback.message.answer(text)
    await state.set_state(AppForm.photo_transfer)
    await callback.answer()

# ШАГ 1: Скриншот передачи
@router.message(AppForm.photo_transfer, F.photo)
async def process_photo_transfer(message: Message, state: FSMContext):
    await state.update_data(photo1=message.photo[-1].file_id)
    text = "🔗 Напишите ссылку на NFT:"
    try:
        await message.answer_photo(photo=PHOTO, caption=text)
    except Exception:
        await message.answer(text)
    await state.set_state(AppForm.nft_link)

@router.message(AppForm.photo_transfer)
async def error_photo_transfer(message: Message):
    await message.answer("❌ Пожалуйста, отправьте именно <b>фотографию</b> (скриншот).")

# ШАГ 2: Ссылка на NFT
@router.message(AppForm.nft_link)
async def process_nft_link(message: Message, state: FSMContext):
    await state.update_data(nft_link=message.text)
    text = "📸 Теперь отправьте скриншот с ТГ-маркета (цену подарка):"
    try:
        await message.answer_photo(photo=PHOTO, caption=text)
    except Exception:
        await message.answer(text)
    await state.set_state(AppForm.photo_market)

# ШАГ 3: Скриншот маркета
@router.message(AppForm.photo_market, F.photo)
async def process_photo_market(message: Message, state: FSMContext):
    await state.update_data(photo2=message.photo[-1].file_id)
    text = "💰 Напишите цену этого NFT (в Stars):"
    try:
        await message.answer_photo(photo=PHOTO, caption=text)
    except Exception:
        await message.answer(text)
    await state.set_state(AppForm.price)

@router.message(AppForm.photo_market)
async def error_photo_market(message: Message):
    await message.answer("❌ Пожалуйста, отправьте именно <b>фотографию</b> (скриншот).")

# ШАГ 4: Цена
@router.message(AppForm.price)
async def process_price(message: Message, state: FSMContext):
    try:
        price = float(message.text.replace(',', '.'))
        if price <= 0: raise ValueError
    except ValueError:
        return await message.answer("❌ Введите корректное число (например, 50).")
    
    data = await state.get_data()
    user_id = message.from_user.id
    username = users_db[user_id]['username']
    
    req_id = str(len(requests_db) + 1)
    requests_db[req_id] = {
        "user_id": user_id,
        "price": price,
        "photo1": data['photo1'],
        "photo2": data['photo2'],
        "link": data['nft_link'],
        "status": "pending"
    }
    
    await bot.send_photo(ADMIN_ID, photo=data['photo1'], caption="📸 <b>Скриншот 1:</b> Передача NFT от мамонтов.")
    
    admin_text = (
        f"🔔 <b>НОВАЯ ЗАЯВКА НА ВЫПЛАТУ!</b>\n\n"
        f"👤 <b>Юзер:</b> @{username} (<code>{user_id}</code>)\n"
        f"🔗 <b>Ссылка на NFT:</b> {data['nft_link']}\n"
        f"💰 <b>Цена NFT:</b> {price} {CURRENCY}\n"
        f"📊 <b>К выплате (90%):</b> {price * 0.9} {CURRENCY}\n"
        f"💼 <b>Твоя комиссия (10%):</b> {price * 0.1} {CURRENCY}\n\n"
        f"📸 <b>Скриншот 2:</b> Цена с маркета\n"
        f"<i>Проверь пруфы и подтверди.</i>"
    )
    admin_kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ ПРИНЯТЬ", callback_data=f"admin_accept_{req_id}"),
            InlineKeyboardButton(text="❌ ОТКЛОНИТЬ", callback_data=f"admin_reject_{req_id}")
        ]
    ])
    await bot.send_photo(ADMIN_ID, photo=data['photo2'], caption=admin_text, reply_markup=admin_kb)
    
    text = "✅ Заявка отправлена на проверку! Ожидайте решения."
    try:
        await message.answer_photo(photo=PHOTO, caption=text)
    except Exception:
        await message.answer(text)
    await state.clear()

# --- ВЫВОД СРЕДСТВ ---
@router.callback_query(F.data == "withdraw")
async def withdraw_start(callback: CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    balance = users_db[user_id]['balance']
    
    if balance <= 0:
        return await callback.answer("❌ У вас нет средств для вывода.", show_alert=True)
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🌟 В Stars", callback_data="withdraw_stars")],
        [InlineKeyboardButton(text="🏦 На СБП (рубли)", callback_data="withdraw_sbp")]
    ])
    text = (
        f"💸 <b>Выберите способ вывода:</b>\n"
        f"Ваш баланс: {balance} {CURRENCY}\n\n"
        f"<i>(Курс СБП уточняйте у администратора)</i>"
    )
    await callback.message.delete()
    try:
        await callback.message.answer_photo(photo=PHOTO, caption=text, reply_markup=kb)
    except Exception:
        await callback.message.answer(text, reply_markup=kb)
    await callback.answer()

@router.callback_query(F.data == "withdraw_stars")
async def withdraw_stars_start(callback: CallbackQuery, state: FSMContext):
    await state.update_data(method='stars')
    text = "💸 <b>Введите сумму в Stars для вывода:</b>"
    await callback.message.delete()
    try:
        await callback.message.answer_photo(photo=PHOTO, caption=text)
    except Exception:
        await callback.message.answer(text)
    await state.set_state(WithdrawForm.amount)

@router.callback_query(F.data == "withdraw_sbp")
async def withdraw_sbp_start(callback: CallbackQuery, state: FSMContext):
    await state.update_data(method='sbp')
    text = "💸 <b>Введите сумму в Stars для вывода (конвертируем в рубли по курсу):</b>"
    await callback.message.delete()
    try:
        await callback.message.answer_photo(photo=PHOTO, caption=text)
    except Exception:
        await callback.message.answer(text)
    await state.set_state(WithdrawForm.amount)

@router.message(WithdrawForm.amount)
async def withdraw_amount(message: Message, state: FSMContext):
    try:
        amount = float(message.text.replace(',', '.'))
        if amount <= 0: raise ValueError
    except ValueError:
        return await message.answer("❌ Введите корректное число.")
    
    user_id = message.from_user.id
    if amount > users_db[user_id]['balance']:
        return await message.answer(f"❌ Недостаточно средств. Ваш баланс: {users_db[user_id]['balance']} {CURRENCY}")
    
    await state.update_data(amount=amount)
    data = await state.get_data()
    
    if data.get('method') == 'sbp':
        text = "💳 <b>Отправьте номер телефона</b>, привязанный к СБП (например, +79001234567):"
        try:
            await message.answer_photo(photo=PHOTO, caption=text)
        except Exception:
            await message.answer(text)
        await state.set_state(WithdrawForm.wallet_sbp)
    else:
        text = "💳 <b>Отправьте ваш юзернейм</b> для перевода Stars (например, @username):"
        try:
            await message.answer_photo(photo=PHOTO, caption=text)
        except Exception:
            await message.answer(text)
        await state.set_state(WithdrawForm.wallet_stars)

@router.message(WithdrawForm.wallet_stars)
async def withdraw_wallet_stars(message: Message, state: FSMContext):
    data = await state.get_data()
    amount = data['amount']
    wallet = message.text
    user_id = message.from_user.id
    username = users_db[user_id]['username']
    
    users_db[user_id]['balance'] -= amount
    
    admin_text = (
        f"💸 <b>ЗАЯВКА НА ВЫВОД (STARS)!</b>\n\n"
        f"👤 <b>Юзер:</b> @{username} (<code>{user_id}</code>)\n"
        f"💰 <b>Сумма:</b> {amount} {CURRENCY}\n"
        f"💳 <b>Юзернейм для Stars:</b> {wallet}\n\n"
        f"<i>Переведите средства вручную и подтвердите.</i>"
    )
    admin_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Я ВЫПЛАТИЛ", callback_data=f"paid_{user_id}_{amount}")]
    ])
    
    await bot.send_message(ADMIN_ID, admin_text, reply_markup=admin_kb)
    text = "✅ Заявка на вывод в Stars отправлена!"
    try:
        await message.answer_photo(photo=PHOTO, caption=text)
    except Exception:
        await message.answer(text)
    await state.clear()

@router.message(WithdrawForm.wallet_sbp)
async def withdraw_wallet_sbp(message: Message, state: FSMContext):
    data = await state.get_data()
    amount = data['amount']
    phone = message.text
    user_id = message.from_user.id
    username = users_db[user_id]['username']
    
    users_db[user_id]['balance'] -= amount
    
    admin_text = (
        f"💸 <b>ЗАЯВКА НА ВЫВОД (СБП)!</b>\n\n"
        f"👤 <b>Юзер:</b> @{username} (<code>{user_id}</code>)\n"
        f"💰 <b>Сумма:</b> {amount} {CURRENCY}\n"
        f"📱 <b>Телефон (СБП):</b> {phone}\n\n"
        f"<i>Сконвертируй в рубли по курсу и переведи через СБП.</i>"
    )
    admin_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Я ВЫПЛАТИЛ", callback_data=f"paid_{user_id}_{amount}")]
    ])
    
    await bot.send_message(ADMIN_ID, admin_text, reply_markup=admin_kb)
    text = "✅ Заявка на вывод через СБП отправлена!"
    try:
        await message.answer_photo(photo=PHOTO, caption=text)
    except Exception:
        await message.answer(text)
    await state.clear()

# ==========================================
#               АДМИН-ЧАСТЬ
# ==========================================

@router.callback_query(F.data.startswith("admin_accept_"))
async def accept_app(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID: return
    req_id = callback.data.split("_")[2]
    req = requests_db.get(req_id)
    
    if not req or req['status'] != 'pending':
        return await callback.answer("Ошибка: заявка не найдена.", show_alert=True)
    
    req['status'] = 'accepted'
    user_id = req['user_id']
    amount_to_pay = req['price'] * 0.9
    
    users_db[user_id]['balance'] += amount_to_pay
    
    text = (
        f"🎉 <b>Заявка одобрена!</b>\n"
        f"Вам начислено <b>{amount_to_pay} {CURRENCY}</b> на баланс.\n"
        f"Теперь вы можете вывести их через кнопку «Вывести»."
    )
    try:
        await bot.send_photo(user_id, photo=PHOTO, caption=text)
    except Exception:
        await bot.send_message(user_id, text)
    
    if callback.message.caption:
        await callback.message.edit_caption(caption=callback.message.caption + "\n\n✅ <b>ПРИНЯТО И НАЧИСЛЕНО</b>")
    else:
        await callback.message.edit_text(callback.message.text + "\n\n✅ <b>ПРИНЯТО И НАЧИСЛЕНО</b>")
    await callback.answer("Заявка принята, баланс начислен!")

@router.callback_query(F.data.startswith("admin_reject_"))
async def reject_app(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID: return
    req_id = callback.data.split("_")[2]
    req = requests_db.get(req_id)
    
    if not req or req['status'] != 'pending':
        return await callback.answer("Ошибка.", show_alert=True)
    
    req['status'] = 'rejected'
    user_id = req['user_id']
    
    text = (
        f"❌ <b>Заявка отклонена.</b>\n"
        f"Администратор не подтвердил ваши пруфы."
    )
    try:
        await bot.send_photo(user_id, photo=PHOTO, caption=text)
    except Exception:
        await bot.send_message(user_id, text)
    
    if callback.message.caption:
        await callback.message.edit_caption(caption=callback.message.caption + "\n\n❌ <b>ОТКЛОНЕНО</b>")
    else:
        await callback.message.edit_text(callback.message.text + "\n\n❌ <b>ОТКЛОНЕНО</b>")
    await callback.answer("Заявка отклонена.")

@router.callback_query(F.data.startswith("paid_"))
async def confirm_paid(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID: return
    parts = callback.data.split("_")
    user_id = int(parts[1])
    amount = float(parts[2])
    
    text = f"✅ <b>Выплата {amount} {CURRENCY} произведена!</b>\nСпасибо за работу!"
    try:
        await bot.send_photo(user_id, photo=PHOTO, caption=text)
    except Exception:
        await bot.send_message(user_id, text)
        
    await callback.message.edit_text(callback.message.text + "\n\n✅ <b>ВЫПЛАЧЕНО</b>")
    await callback.answer("Пользователь уведомлен о выплате.")

@router.message(Command("add"))
async def add_balance(message: Message):
    if message.from_user.id != ADMIN_ID: return
    try:
        parts = message.text.split()
        if len(parts) != 3: raise ValueError
        username = parts[1].replace("@", "").lower()
        amount = float(parts[2])
        
        found_id = None
        for uid, data in users_db.items():
            if data['username'].lower() == username:
                found_id = uid
                break
        
        if not found_id:
            return await message.answer("❌ Юзер не найден в базе.")
        
        users_db[found_id]['balance'] += amount
        await message.answer(f"✅ Начислено {amount} {CURRENCY} юзеру @{username}.")
        
        text = f"💰 Вам начислено {amount} {CURRENCY}!"
        try:
            await bot.send_photo(found_id, photo=PHOTO, caption=text)
        except Exception:
            await bot.send_message(found_id, text)
    except:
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
