import os
import logging
from datetime import datetime, timedelta
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Float, Boolean, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.exc import SQLAlchemyError
from contextlib import contextmanager

# Настройка логирования
logger = logging.getLogger(__name__)

# База данных
DATABASE_URL = os.getenv(
    'DATABASE_URL', 'postgresql://user:password@localhost:5432/beauty_salon_bot')
engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class User(Base):
    """Модель пользователя"""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    telegram_id = Column(Integer, unique=True, index=True, nullable=False)
    name = Column(String(100), nullable=False)
    phone = Column(String(20), nullable=True)
    email = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    is_active = Column(Boolean, default=True)


class Booking(Base):
    """Модель записи"""
    __tablename__ = "bookings"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=False, index=True)
    telegram_id = Column(Integer, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    service = Column(String(200), nullable=False)
    booking_date = Column(String(10), nullable=False)  # YYYY-MM-DD
    booking_time = Column(String(5), nullable=False)   # HH:MM
    price = Column(Float, nullable=False)
    # active, cancelled, completed
    status = Column(String(20), default='active')
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow,
                        onupdate=datetime.utcnow)
    reminder_sent = Column(Boolean, default=False)
    notes = Column(Text, nullable=True)


class Service(Base):
    """Модель услуг"""
    __tablename__ = "services"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    price = Column(Float, nullable=False)
    duration = Column(Integer, default=60)  # в минутах
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)


# Создание таблиц
def create_tables():
    """Создание всех таблиц в базе данных"""
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Таблицы базы данных созданы успешно")
    except SQLAlchemyError as e:
        logger.error(f"Ошибка создания таблиц: {e}")
        raise


@contextmanager
def get_db_session():
    """Контекстный менеджер для работы с сессией базы данных"""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception as e:
        session.rollback()
        logger.error(f"Ошибка в сессии базы данных: {e}")
        raise
    finally:
        session.close()


# Функции для работы с пользователями
def get_or_create_user(telegram_id: int, name: str = None) -> dict:
    """Получение или создание пользователя"""
    with get_db_session() as session:
        try:
            user = session.query(User).filter(
                User.telegram_id == telegram_id).first()

            if not user:
                user = User(
                    telegram_id=telegram_id,
                    name=name or f"User_{telegram_id}"
                )
                session.add(user)
                session.flush()
                logger.info(f"Создан новый пользователь: {telegram_id}")
            else:
                # Обновляем имя если оно изменилось
                if name and user.name != name:
                    user.name = name
                    logger.info(
                        f"Обновлено имя пользователя {telegram_id}: {name}")

            return {
                'id': user.id,
                'telegram_id': user.telegram_id,
                'name': user.name,
                'phone': user.phone,
                'email': user.email,
                'created_at': user.created_at
            }
        except SQLAlchemyError as e:
            logger.error(f"Ошибка работы с пользователем {telegram_id}: {e}")
            raise


def get_user_name(telegram_id: int) -> str:
    """Получение имени пользователя"""
    with get_db_session() as session:
        try:
            user = session.query(User).filter(
                User.telegram_id == telegram_id).first()
            return user.name if user else None
        except SQLAlchemyError as e:
            logger.error(
                f"Ошибка получения имени пользователя {telegram_id}: {e}")
            return None


# Функции для работы с записями
def create_booking(user_id: int, name: str, service: str, booking_date: str,
                   booking_time: str, price: float, telegram_id: int = None) -> int:
    """Создание новой записи"""
    with get_db_session() as session:
        try:
            booking = Booking(
                user_id=user_id,
                telegram_id=telegram_id or user_id,
                name=name,
                service=service,
                booking_date=booking_date,
                booking_time=booking_time,
                price=price
            )
            session.add(booking)
            session.flush()
            booking_id = booking.id

            logger.info(
                f"Создана запись #{booking_id} для пользователя {user_id}")
            return booking_id
        except SQLAlchemyError as e:
            logger.error(f"Ошибка создания записи: {e}")
            raise


def get_user_bookings(telegram_id: int) -> list:
    """Получение всех активных записей пользователя"""
    with get_db_session() as session:
        try:
            bookings = session.query(Booking).filter(
                Booking.telegram_id == telegram_id,
                Booking.status == 'active',
                Booking.booking_date >= datetime.now().strftime('%Y-%m-%d')
            ).order_by(Booking.booking_date, Booking.booking_time).all()

            return [
                {
                    'id': booking.id,
                    'service': booking.service,
                    'booking_date': booking.booking_date,
                    'booking_time': booking.booking_time,
                    'price': booking.price,
                    'status': booking.status,
                    'created_at': booking.created_at
                }
                for booking in bookings
            ]
        except SQLAlchemyError as e:
            logger.error(
                f"Ошибка получения записей пользователя {telegram_id}: {e}")
            return []


def check_booking_conflict(booking_datetime: datetime) -> bool:
    """Проверка конфликта времени записи"""
    with get_db_session() as session:
        try:
            booking_date = booking_datetime.strftime('%Y-%m-%d')
            booking_time = booking_datetime.strftime('%H:%M')

            # Проверяем есть ли уже запись на это время
            existing_booking = session.query(Booking).filter(
                Booking.booking_date == booking_date,
                Booking.booking_time == booking_time,
                Booking.status == 'active'
            ).first()

            return existing_booking is not None
        except SQLAlchemyError as e:
            logger.error(f"Ошибка проверки конфликта записи: {e}")
            return True  # В случае ошибки считаем что время занято


def cancel_booking(booking_id: int, telegram_id: int) -> bool:
    """Отмена записи"""
    with get_db_session() as session:
        try:
            booking = session.query(Booking).filter(
                Booking.id == booking_id,
                Booking.telegram_id == telegram_id,
                Booking.status == 'active'
            ).first()

            if not booking:
                return False

            booking.status = 'cancelled'
            booking.updated_at = datetime.utcnow()

            logger.info(
                f"Отменена запись #{booking_id} пользователем {telegram_id}")
            return True
        except SQLAlchemyError as e:
            logger.error(f"Ошибка отмены записи {booking_id}: {e}")
            return False


def get_bookings_for_reminder() -> list:
    """Получение записей для отправки напоминаний (завтра)"""
    with get_db_session() as session:
        try:
            tomorrow = (datetime.now() + timedelta(days=1)
                        ).strftime('%Y-%m-%d')

            bookings = session.query(Booking).filter(
                Booking.booking_date == tomorrow,
                Booking.status == 'active',
                Booking.reminder_sent == False
            ).all()

            return [
                {
                    'id': booking.id,
                    'telegram_id': booking.telegram_id,
                    'name': booking.name,
                    'service': booking.service,
                    'booking_date': booking.booking_date,
                    'booking_time': booking.booking_time,
                    'price': booking.price
                }
                for booking in bookings
            ]
        except SQLAlchemyError as e:
            logger.error(f"Ошибка получения записей для напоминаний: {e}")
            return []


def mark_reminder_sent(booking_id: int) -> bool:
    """Отметка о том, что напоминание отправлено"""
    with get_db_session() as session:
        try:
            booking = session.query(Booking).filter(
                Booking.id == booking_id).first()
            if booking:
                booking.reminder_sent = True
                booking.updated_at = datetime.utcnow()
                return True
            return False
        except SQLAlchemyError as e:
            logger.error(
                f"Ошибка отметки напоминания для записи {booking_id}: {e}")
            return False


def cleanup_old_bookings(days: int = 30) -> int:
    """Очистка старых записей"""
    with get_db_session() as session:
        try:
            cutoff_date = datetime.now() - timedelta(days=days)
            cutoff_date_str = cutoff_date.strftime('%Y-%m-%d')

            deleted_count = session.query(Booking).filter(
                Booking.booking_date < cutoff_date_str,
                Booking.status.in_(['completed', 'cancelled'])
            ).delete()

            logger.info(f"Удалено {deleted_count} старых записей")
            return deleted_count
        except SQLAlchemyError as e:
            logger.error(f"Ошибка очистки старых записей: {e}")
            return 0


def get_statistics() -> dict:
    """Получение статистики"""
    with get_db_session() as session:
        try:
            total_users = session.query(User).count()
            total_bookings = session.query(Booking).count()
            active_bookings = session.query(Booking).filter(
                Booking.status == 'active').count()

            # Записи на сегодня
            today = datetime.now().strftime('%Y-%m-%d')
            today_bookings = session.query(Booking).filter(
                Booking.booking_date == today,
                Booking.status == 'active'
            ).count()

            # Записи на завтра
            tomorrow = (datetime.now() + timedelta(days=1)
                        ).strftime('%Y-%m-%d')
            tomorrow_bookings = session.query(Booking).filter(
                Booking.booking_date == tomorrow,
                Booking.status == 'active'
            ).count()

            return {
                'total_users': total_users,
                'total_bookings': total_bookings,
                'active_bookings': active_bookings,
                'today_bookings': today_bookings,
                'tomorrow_bookings': tomorrow_bookings,
                'last_updated': datetime.utcnow().isoformat()
            }
        except SQLAlchemyError as e:
            logger.error(f"Ошибка получения статистики: {e}")
            return {
                'error': str(e),
                'last_updated': datetime.utcnow().isoformat()
            }


# Инициализация базы данных
def init_database():
    """Инициализация базы данных"""
    try:
        create_tables()

        # Добавляем базовые услуги если их нет
        with get_db_session() as session:
            if session.query(Service).count() == 0:
                services = [
                    Service(name='💇‍♀️ Стрижка', price=1500, duration=60),
                    Service(name='💅 Маникюр', price=2000, duration=90),
                    Service(name='💆‍♀️ Массаж', price=2500, duration=60),
                    Service(name='🎨 Окрашивание', price=3500, duration=120),
                    Service(name='✨ Макияж', price=2000, duration=90)
                ]

                for service in services:
                    session.add(service)

                logger.info("Добавлены базовые услуги")

        logger.info("База данных инициализирована успешно")
        return True
    except Exception as e:
        logger.error(f"Ошибка инициализации базы данных: {e}")
        return False


if __name__ == "__main__":
    # Инициализация при запуске модуля
    init_database()
