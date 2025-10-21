import os
from aiogram import Bot, Dispatcher, types
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.filters import CommandStart
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
from datetime import datetime, timedelta
import logging

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('bot.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Инициализация бота
BOT_TOKEN = os.getenv('BOT_TOKEN', 'YOUR_BOT_TOKEN_HERE')
bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# Состояния для FSM


class BookingStates(StatesGroup):
    waiting_for_name = State()
    waiting_for_service = State()
    waiting_for_date = State()
    waiting_for_time = State()
    confirming = State()
    cancelling = State()


# Услуги салона
SERVICES = {
    '💇‍♀️ Стрижка': 1500,
    '💅 Маникюр': 2000,
    '💆‍♀️ Массаж': 2500,
    '🎨 Окрашивание': 3500,
    '✨ Макияж': 2000
}

# Клавиатуры


def get_main_keyboard():
    keyboard = [
        [KeyboardButton(text='💅 Записаться')],
        [KeyboardButton(text='📅 Мои записи')],
        [KeyboardButton(text='ℹ️ Контакты')]
    ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)


def get_services_keyboard():
    keyboard = [[KeyboardButton(text=service)] for service in SERVICES.keys()]
    keyboard.append([KeyboardButton(text='◀️ Назад')])
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)


def get_cancel_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text='❌ Отменить')]],
        resize_keyboard=True
    )

# Обработчик команды /start


@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    user_name = message.from_user.first_name or "друг"
    welcome_text = (
        f"👋 Привет, {user_name}! Добро пожаловать в салон красоты *Belle Vie*!\n\n"
        "Я помогу вам записаться на услуги или посмотреть ваши записи.\n"
        "Выберите действие:"
    )
    await message.answer(welcome_text, reply_markup=get_main_keyboard(), parse_mode='Markdown')
    logger.info(f"Пользователь {message.from_user.id} начал работу с ботом")

# Обработчик кнопки "Записаться"


@dp.message(lambda message: message.text == '💅 Записаться')
async def start_booking(message: types.Message, state: FSMContext):
    try:
        from database import get_user_name, get_or_create_user

        # Создаем или получаем пользователя
        user_data = get_or_create_user(
            message.from_user.id, message.from_user.first_name)
        user_name = user_data['name']

        if user_name and user_name != f"User_{message.from_user.id}":
            await state.update_data(name=user_name)
            await message.answer(
                f"Отлично, {user_name}! 🌟\nВыберите услугу:",
                reply_markup=get_services_keyboard()
            )
            await state.set_state(BookingStates.waiting_for_service)
        else:
            await message.answer(
                "Как мне к вам обращаться? 😊\nНапишите ваше имя:",
                reply_markup=get_cancel_keyboard()
            )
            await state.set_state(BookingStates.waiting_for_name)

        logger.info(
            f"Пользователь {message.from_user.id} начал процесс записи")
    except Exception as e:
        logger.error(
            f"Ошибка начала записи для пользователя {message.from_user.id}: {e}")
        await message.answer(
            "❌ Произошла ошибка. Попробуйте позже или обратитесь в поддержку.",
            reply_markup=get_main_keyboard()
        )

# Обработчик ввода имени


@dp.message(BookingStates.waiting_for_name)
async def process_name(message: types.Message, state: FSMContext):
    if message.text == '❌ Отменить':
        await cancel_booking(message, state)
        return

    name = message.text.strip()
    if len(name) < 2:
        await message.answer("Пожалуйста, введите корректное имя (минимум 2 символа):")
        return

    await state.update_data(name=name)
    await message.answer(
        f"Приятно познакомиться, {name}! ✨\nВыберите услугу:",
        reply_markup=get_services_keyboard()
    )
    await state.set_state(BookingStates.waiting_for_service)

# Обработчик выбора услуги


@dp.message(BookingStates.waiting_for_service)
async def process_service(message: types.Message, state: FSMContext):
    if message.text == '◀️ Назад':
        await message.answer("Главное меню:", reply_markup=get_main_keyboard())
        await state.clear()
        return

    if message.text not in SERVICES:
        await message.answer("Пожалуйста, выберите услугу из списка:")
        return

    await state.update_data(service=message.text, price=SERVICES[message.text])
    await message.answer(
        f"Отличный выбор! 💖\n\n"
        f"Введите желаемую дату в формате ДД.ММ.ГГГГ\n"
        f"Например: {(datetime.now() + timedelta(days=1)).strftime('%d.%m.%Y')}",
        reply_markup=get_cancel_keyboard()
    )
    await state.set_state(BookingStates.waiting_for_date)

# Обработчик ввода даты


@dp.message(BookingStates.waiting_for_date)
async def process_date(message: types.Message, state: FSMContext):
    if message.text == '❌ Отменить':
        await cancel_booking(message, state)
        return

    try:
        booking_date = datetime.strptime(
            message.text.strip(), '%d.%m.%Y').date()

        if booking_date < datetime.now().date():
            await message.answer("❌ Нельзя записаться на прошедшую дату. Попробуйте снова:")
            return

        if booking_date > datetime.now().date() + timedelta(days=90):
            await message.answer("❌ Запись возможна только на ближайшие 90 дней. Попробуйте снова:")
            return

        await state.update_data(date=booking_date.strftime('%Y-%m-%d'))
        await message.answer(
            "Отлично! ⏰\n\n"
            "Теперь введите желаемое время в формате ЧЧ:ММ\n"
            "Например: 14:30\n\n"
            "Рабочее время: 09:00 - 20:00"
        )
        await state.set_state(BookingStates.waiting_for_time)

    except ValueError:
        await message.answer(
            "❌ Неверный формат даты.\n"
            "Используйте формат ДД.ММ.ГГГГ (например, 25.12.2025):"
        )

# Обработчик ввода времени


@dp.message(BookingStates.waiting_for_time)
async def process_time(message: types.Message, state: FSMContext):
    if message.text == '❌ Отменить':
        await cancel_booking(message, state)
        return

    try:
        booking_time = datetime.strptime(message.text.strip(), '%H:%M').time()

        # Проверка рабочего времени
        if booking_time < datetime.strptime('09:00', '%H:%M').time() or \
           booking_time > datetime.strptime('20:00', '%H:%M').time():
            await message.answer("❌ Пожалуйста, выберите время с 09:00 до 20:00:")
            return

        await state.update_data(time=booking_time.strftime('%H:%M'))

        # Показываем подтверждение
        data = await state.get_data()
        confirmation_text = (
            "📋 *Подтверждение записи*\n\n"
            f"👤 Имя: {data['name']}\n"
            f"💅 Услуга: {data['service']}\n"
            f"💰 Стоимость: {data['price']} ₽\n"
            f"📅 Дата: {datetime.strptime(data['date'], '%Y-%m-%d').strftime('%d.%m.%Y')}\n"
            f"⏰ Время: {data['time']}\n\n"
            "Всё верно?"
        )

        keyboard = [
            [KeyboardButton(text='✅ Подтвердить')],
            [KeyboardButton(text='❌ Отменить')]
        ]

        await message.answer(
            confirmation_text,
            reply_markup=ReplyKeyboardMarkup(
                keyboard=keyboard, resize_keyboard=True),
            parse_mode='Markdown'
        )
        await state.set_state(BookingStates.confirming)

    except ValueError:
        await message.answer(
            "❌ Неверный формат времени.\n"
            "Используйте формат ЧЧ:ММ (например, 14:30):"
        )

# Подтверждение записи


@dp.message(BookingStates.confirming)
async def confirm_booking(message: types.Message, state: FSMContext):
    try:
        if message.text == '❌ Отменить':
            await cancel_booking(message, state)
            return

        if message.text != '✅ Подтвердить':
            await message.answer("Пожалуйста, подтвердите или отмените запись:")
            return

        data = await state.get_data()
        from database import create_booking, check_booking_conflict, get_or_create_user

        # Проверка конфликтов
        booking_datetime = datetime.strptime(
            f"{data['date']} {data['time']}", '%Y-%m-%d %H:%M')
        if check_booking_conflict(booking_datetime):
            await message.answer(
                "❌ К сожалению, это время уже занято.\n"
                "Пожалуйста, выберите другое время:",
                reply_markup=get_cancel_keyboard()
            )
            await state.set_state(BookingStates.waiting_for_time)
            return

        # Получаем или создаем пользователя
        user_data = get_or_create_user(message.from_user.id, data['name'])

        # Сохранение записи
        booking_id = create_booking(
            user_id=user_data['id'],
            name=data['name'],
            service=data['service'],
            booking_date=data['date'],
            booking_time=data['time'],
            price=data['price'],
            telegram_id=message.from_user.id
        )

        success_text = (
            "✅ *Ваша запись успешно создана!*\n\n"
            f"💅 Услуга: {data['service']}\n"
            f"📅 Дата: {datetime.strptime(data['date'], '%Y-%m-%d').strftime('%d.%m.%Y')}\n"
            f"⏰ Время: {data['time']}\n"
            f"💰 Стоимость: {data['price']} ₽\n\n"
            "Мы отправим вам напоминание за день до визита! 💌\n"
            "До встречи в салоне Belle Vie! 💖"
        )

        await message.answer(success_text, reply_markup=get_main_keyboard(), parse_mode='Markdown')
        await state.clear()

        logger.info(
            f"Создана запись #{booking_id} для пользователя {message.from_user.id}")

    except Exception as e:
        logger.error(
            f"Ошибка подтверждения записи для пользователя {message.from_user.id}: {e}")
        await message.answer(
            "❌ Произошла ошибка при создании записи. Попробуйте позже.",
            reply_markup=get_main_keyboard()
        )
        await state.clear()

# Отмена записи


async def cancel_booking(message: types.Message, state: FSMContext):
    await message.answer(
        "❌ Запись отменена.\n\nЧем ещё могу помочь?",
        reply_markup=get_main_keyboard()
    )
    await state.clear()

# Просмотр записей


@dp.message(lambda message: message.text == '📅 Мои записи')
async def view_bookings(message: types.Message):
    try:
        from database import get_user_bookings

        bookings = get_user_bookings(message.from_user.id)

        if not bookings:
            await message.answer("У вас пока нет активных записей. 📅")
            return

        response = "📅 *Ваши записи:*\n\n"
        for booking in bookings:
            response += (
                f"🆔 Запись #{booking['id']}\n"
                f"💅 {booking['service']}\n"
                f"📅 {datetime.strptime(booking['booking_date'], '%Y-%m-%d').strftime('%d.%m.%Y')} в {booking['booking_time']}\n"
                f"💰 {booking['price']} ₽\n"
                f"───────────────\n\n"
            )

        # Добавляем кнопку отмены записи
        keyboard = [
            [KeyboardButton(text='❌ Отменить запись')],
            [KeyboardButton(text='◀️ Главное меню')]
        ]

        await message.answer(
            response,
            reply_markup=ReplyKeyboardMarkup(
                keyboard=keyboard, resize_keyboard=True),
            parse_mode='Markdown'
        )

        logger.info(
            f"Пользователь {message.from_user.id} просмотрел свои записи")
    except Exception as e:
        logger.error(
            f"Ошибка просмотра записей для пользователя {message.from_user.id}: {e}")
        await message.answer(
            "❌ Произошла ошибка при загрузке записей. Попробуйте позже.",
            reply_markup=get_main_keyboard()
        )

# Отмена записи


@dp.message(lambda message: message.text == '❌ Отменить запись')
async def cancel_booking_menu(message: types.Message, state: FSMContext):
    try:
        from database import get_user_bookings

        bookings = get_user_bookings(message.from_user.id)

        if not bookings:
            await message.answer(
                "У вас нет активных записей для отмены. 📅",
                reply_markup=get_main_keyboard()
            )
            return

        # Показываем список записей для отмены
        response = "❌ *Выберите запись для отмены:*\n\n"
        keyboard = []

        for booking in bookings:
            response += (
                f"🆔 #{booking['id']} - {booking['service']}\n"
                f"📅 {datetime.strptime(booking['booking_date'], '%Y-%m-%d').strftime('%d.%m.%Y')} в {booking['booking_time']}\n"
                f"───────────────\n\n"
            )
            keyboard.append(
                [KeyboardButton(text=f"❌ Отменить #{booking['id']}")])

        keyboard.append([KeyboardButton(text='◀️ Главное меню')])

        await message.answer(
            response,
            reply_markup=ReplyKeyboardMarkup(
                keyboard=keyboard, resize_keyboard=True),
            parse_mode='Markdown'
        )

        await state.set_state(BookingStates.cancelling)
        logger.info(
            f"Пользователь {message.from_user.id} выбрал отмену записи")

    except Exception as e:
        logger.error(
            f"Ошибка отмены записи для пользователя {message.from_user.id}: {e}")
        await message.answer(
            "❌ Произошла ошибка. Попробуйте позже.",
            reply_markup=get_main_keyboard()
        )


# Обработчик отмены конкретной записи
@dp.message(BookingStates.cancelling)
async def process_cancel_booking(message: types.Message, state: FSMContext):
    try:
        if message.text == '◀️ Главное меню':
            await message.answer("Главное меню:", reply_markup=get_main_keyboard())
            await state.clear()
            return

        if not message.text.startswith('❌ Отменить #'):
            await message.answer("Пожалуйста, выберите запись для отмены:")
            return

        # Извлекаем ID записи
        booking_id_str = message.text.replace('❌ Отменить #', '')
        try:
            booking_id = int(booking_id_str)
        except ValueError:
            await message.answer("❌ Неверный формат записи. Попробуйте снова:")
            return

        # Отменяем запись
        from database import cancel_booking

        success = cancel_booking(booking_id, message.from_user.id)

        if success:
            await message.answer(
                f"✅ Запись #{booking_id} успешно отменена!\n\n"
                "Если у вас есть вопросы, обращайтесь в поддержку. 💖",
                reply_markup=get_main_keyboard()
            )
            logger.info(
                f"Пользователь {message.from_user.id} отменил запись #{booking_id}")
        else:
            await message.answer(
                "❌ Не удалось отменить запись. Возможно, она уже была отменена или не существует.",
                reply_markup=get_main_keyboard()
            )

        await state.clear()

    except Exception as e:
        logger.error(
            f"Ошибка обработки отмены записи для пользователя {message.from_user.id}: {e}")
        await message.answer(
            "❌ Произошла ошибка при отмене записи. Попробуйте позже.",
            reply_markup=get_main_keyboard()
        )
        await state.clear()


# Контакты


@dp.message(lambda message: message.text == 'ℹ️ Контакты')
async def show_contacts(message: types.Message):
    try:
        contacts_text = (
            "📍 *Салон красоты Belle Vie*\n\n"
            "📞 Телефон: +7 (999) 123-45-67\n"
            "📧 Email: info@bellevie.ru\n"
            "🌐 Сайт: www.bellevie.ru\n\n"
            "🏠 Адрес: г. Москва, ул. Красоты, д. 1\n"
            "🕐 Режим работы: 09:00 - 20:00 (ежедневно)\n\n"
            "Будем рады видеть вас! 💖"
        )
        await message.answer(contacts_text, parse_mode='Markdown')
        logger.info(f"Пользователь {message.from_user.id} запросил контакты")
    except Exception as e:
        logger.error(
            f"Ошибка показа контактов для пользователя {message.from_user.id}: {e}")
        await message.answer(
            "❌ Произошла ошибка при загрузке контактов. Попробуйте позже.",
            reply_markup=get_main_keyboard()
        )

# Функция для отправки напоминаний


async def send_reminder(user_id: int, booking_info: dict):
    """Отправка напоминания о записи"""
    try:
        reminder_text = (
            "💌 *Напоминание о записи*\n\n"
            f"Напоминаем, что вы записаны на *{booking_info['service']}* "
            f"завтра в *{booking_info['booking_time']}*.\n\n"
            "До встречи в салоне *Belle Vie*! 💖\n\n"
            "📍 Адрес: г. Москва, ул. Красоты, д. 1"
        )
        await bot.send_message(user_id, reminder_text, parse_mode='Markdown')
        logger.info(
            f"Отправлено напоминание пользователю {user_id} о записи #{booking_info['id']}")
        return True
    except Exception as e:
        logger.error(
            f"Ошибка отправки напоминания пользователю {user_id}: {e}")
        return False

# Обработчик кнопки "Главное меню"


@dp.message(lambda message: message.text == '◀️ Главное меню')
async def return_to_main_menu(message: types.Message, state: FSMContext):
    """Возврат в главное меню"""
    try:
        await state.clear()
        await message.answer(
            "Главное меню:",
            reply_markup=get_main_keyboard()
        )
        logger.info(
            f"Пользователь {message.from_user.id} вернулся в главное меню")
    except Exception as e:
        logger.error(
            f"Ошибка возврата в главное меню для пользователя {message.from_user.id}: {e}")
        await message.answer(
            "❌ Произошла ошибка. Попробуйте позже.",
            reply_markup=get_main_keyboard()
        )


# Обработчик неизвестных сообщений
@dp.message()
async def handle_unknown_message(message: types.Message):
    """Обработка неизвестных сообщений"""
    try:
        await message.answer(
            "🤔 Я не понимаю эту команду.\n\n"
            "Используйте кнопки меню для навигации:",
            reply_markup=get_main_keyboard()
        )
        logger.info(
            f"Пользователь {message.from_user.id} отправил неизвестное сообщение: {message.text}")
    except Exception as e:
        logger.error(
            f"Ошибка обработки неизвестного сообщения от пользователя {message.from_user.id}: {e}")


# Экспорт для использования в других модулях
__all__ = ['bot', 'dp', 'send_reminder']
