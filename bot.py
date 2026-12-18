import asyncio
import csv
import os
from datetime import datetime
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import CommandStart, CommandObject, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
)

# ================= НАСТРОЙКИ =================
BOT_TOKEN = "9164613239:AAG27egyUueADC66GrxYtpiHZFGpf1E8_F8"
GROUP_ID = -1005621877844  # Чат для заявок
ADMIN_ID = 1848401238      # Твой личный ID для команд /base и /send
DB_FILE = "guests_base.csv"
# =============================================

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


class BookingState(StatesGroup):
    waiting_for_date = State()
    waiting_for_phone = State()


class BroadcastState(StatesGroup):
    waiting_for_text = State()


def save_guest(user: types.User, source: str = "Прямой вход"):
    file_exists = os.path.isfile(DB_FILE)
    existing_ids = set()
    if file_exists:
        with open(DB_FILE, mode="r", encoding="utf-8-sig") as f:
            reader = csv.reader(f, delimiter=";")
            for row in reader:
                if row:
                    existing_ids.add(row[0])

    if str(user.id) not in existing_ids:
        with open(DB_FILE, mode="a", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f, delimiter=";")
            if not file_exists:
                writer.writerow(["ID", "Имя", "Username", "Источник", "Дата входа"])
            writer.writerow([
                user.id,
                user.full_name,
                f"@{user.username}" if user.username else "нет",
                source,
                datetime.now().strftime("%d.%m.%Y %H:%M")
            ])


def main_menu_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🧮 Рассчитать праздник", callback_data="calc_start")],
        [InlineKeyboardButton(text="🎮 Записаться на игру (1 час)", callback_data="book_single")],
        [InlineKeyboardButton(text="🎁 Забрать бонус в клубе (+15 мин)", callback_data="qr_bonus")],
        [InlineKeyboardButton(text="📍 Адрес и контакты", callback_data="contacts")]
    ])


def back_to_menu_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🏠 В главное меню", callback_data="main_menu")]
    ])


@dp.message(CommandStart())
async def cmd_start(message: types.Message, command: CommandObject, state: FSMContext):
    await state.clear()
    args = command.args

    if args == "club":
        save_guest(message.from_user, source="QR в клубе")
        text = (
            "Привет! Рады видеть тебя в VR Arena! 🎉\n\n"
            "Покажи этот экран администратору прямо сейчас, чтобы забрать +15 минут игры в подарок "
            "(за сторис с отметкой @vrarena_tyumen или отзыв с фото на 2ГИС / Яндекс Картах).\n\n"
            "А ещё мы сохранили твой контакт в закрытый список друзей клуба — будем присылать сюда "
            "секретные скидки на горящие окна!"
        )
        await message.answer(text, reply_markup=back_to_menu_kb())
    else:
        save_guest(message.from_user, source="Прямой вход")
        text = (
            "Привет! Это помощник VR Arena в Тюмени (ул. Широтная, 112 к.3, МЖК).\n\n"
            "Помогу за 30 секунд рассчитать стоимость праздника или записаться на игру. Выбирай 👇"
        )
        await message.answer(text, reply_markup=main_menu_kb())


@dp.callback_query(F.data == "main_menu")
async def cb_main_menu(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("Выбери нужный раздел 👇", reply_markup=main_menu_kb())


@dp.callback_query(F.data == "calc_start")
async def cb_calc_start(callback: types.CallbackQuery):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎂 День рождения", callback_data="fmt_ДР")],
        [InlineKeyboardButton(text="🎓 Праздник для класса", callback_data="fmt_Класс")],
        [InlineKeyboardButton(text="💼 Корпоратив", callback_data="fmt_Корпоратив")],
        [InlineKeyboardButton(text="🕹 Просто компанией", callback_data="fmt_Компания")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="main_menu")]
    ])
    await callback.message.edit_text("Какое мероприятие планируете?", reply_markup=kb)


@dp.callback_query(F.data.startswith("fmt_"))
async def cb_calc_people(callback: types.CallbackQuery, state: FSMContext):
    event_type = callback.data.split("_")[1]
    await state.update_data(event_type=event_type)

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="До 10 человек", callback_data="ppl_10")],
        [InlineKeyboardButton(text="11–15 человек", callback_data="ppl_15")],
        [InlineKeyboardButton(text="16–25 человек", callback_data="ppl_25")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="calc_start")]
    ])
    text = (
        f"Формат: {event_type}.\n\n"
        "Сколько примерно будет участников? (У нас 10 беспроводных шлемов PICO 4 Ultra: "
        "до 10 человек играют одновременно, от 11 до 25 — турниром сменами)."
    )
    await callback.message.edit_text(text, reply_markup=kb)


@dp.callback_query(F.data.startswith("ppl_"))
async def cb_calc_result(callback: types.CallbackQuery, state: FSMContext):
    ppl = callback.data.split("_")[1]
    data = await state.get_data()
    event_type = data.get("event_type", "Праздник")

    if ppl == "10":
        pack = "До 10 чел. (2 часа)"
        text = (
            f"Отлично! Для формата {event_type} (до 10 чел.) подойдёт пакет «Праздник под ключ» (2 часа):\n\n"
            "• 1 час командной игры на VR-арене (24 игры на выбор)\n"
            "• 1 час в банкетной зоне со столом, чаем и Smart TV бесплатно\n"
            "• Свою пиццу, торт и напитки можно принести с собой без доплат!\n\n"
            "💰 Стоимость за всю компанию:\n"
            "• В будни (Пн–Чт): 9 000 ₽ (именинникам скидка 20% = 7 200 ₽)\n"
            "• В выходные (Пт–Вс): 11 000 ₽ (имениннику подарок!)"
        )
    elif ppl == "15":
        pack = "11–15 чел. (3 часа)"
        text = (
            f"Для формата {event_type} (11–15 чел.) проводим «Большой праздник / Лофт + VR» (3 часа):\n\n"
            "• 3 часа закрытой площадки (200 м²) с банкетной зоной и большим ТВ\n"
            "• 1,5–2 часа на VR-арене турниром сменами по 8–10 человек\n"
            "• Своя еда, торт и напитки без ресторанных наценок\n\n"
            "💰 Стоимость: от 15 000 ₽ (зависит от дня недели)."
        )
    else:
        pack = "16–25 чел. (3 часа)"
        text = (
            f"Для больших групп {event_type} (16–25 чел.) делаем 3-часовой командный VR-турнир сменами:\n\n"
            "• Делим всех на 2–3 команды по 10 человек (пока одна играет, остальные за столом смотрят трансляцию на ТВ)\n"
            "• Банкетная зона открыта все 3 часа, еду и сладости можно принести свои\n"
            "• Награждение грамотами (учителю/организатору бесплатно!)\n\n"
            "💰 Стоимость: от 1 000 ₽ с человека (или фикс от 20 000 ₽)."
        )

    await state.update_data(package=f"{event_type} — {pack}")
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Проверить даты и забронировать", callback_data="start_booking")],
        [InlineKeyboardButton(text="🔄 Посчитать заново", callback_data="calc_start")]
    ])
    await callback.message.edit_text(text, reply_markup=kb)


@dp.callback_query(F.data == "book_single")
async def cb_book_single(callback: types.CallbackQuery, state: FSMContext):
    await state.update_data(package="Открытая игра (1 час)")
    text = (
        "🎮 Открытая игра на VR-арене (60 минут):\n"
        "• Будни (Пн–Чт): 1 000 ₽ / чел.\n"
        "• Выходные (Пт–Вс): 1 300 ₽ / чел.\n\n"
        "Напишите, на какую дату, время и сколько человек хотите записаться?"
    )
    await state.set_state(BookingState.waiting_for_date)
    await callback.message.edit_text(text)


@dp.callback_query(F.data == "start_booking")
async def cb_start_booking(callback: types.CallbackQuery, state: FSMContext):
    await state.set_state(BookingState.waiting_for_date)
    await callback.message.edit_text("На какую дату и примерное время планируете праздник? Напишите сообщением 👇")


@dp.message(BookingState.waiting_for_date)
async def process_date(message: types.Message, state: FSMContext):
    await state.update_data(date_info=message.text)
    await state.set_state(BookingState.waiting_for_phone)
    kb = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📱 Отправить номер телефона", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True
    )
    await message.answer(
        "Отлично! Теперь нажмите кнопку ниже, чтобы отправить телефон (или напишите его вручную) — "
        "администратор свяжется с вами в течение 10 минут:",
        reply_markup=kb
    )


@dp.message(BookingState.waiting_for_phone)
async def process_phone(message: types.Message, state: FSMContext):
    phone = message.contact.phone_number if message.contact else message.text
    data = await state.get_data()

    admin_msg = (
        "🔥 НОВАЯ ЗАЯВКА ИЗ TELEGRAM-БОТА!\n\n"
        f"👤 Клиент: {message.from_user.full_name} (@{message.from_user.username or 'нет'})\n"
        f"📦 Пакет: {data.get('package', 'Не указан')}\n"
        f"📅 Дата/время: {data.get('date_info', 'Не указана')}\n"
        f"📞 Телефон: {phone}"
    )

    try:
        await bot.send_message(GROUP_ID, admin_msg)
    except Exception as e:
        await bot.send_message(ADMIN_ID, f"⚠️ Не удалось отправить в группу ({e}):\n\n{admin_msg}")

    await message.answer(
        "✅ Спасибо! Заявка передана администратору VR Arena.\n"
        "Скоро свяжемся с вами! Если вопрос срочный, звоните: +7 (982) 978-44-80.",
        reply_markup=ReplyKeyboardRemove()
