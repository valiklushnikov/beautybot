import os
import asyncio
import logging
from datetime import datetime, timedelta
from celery import Celery
from celery.schedules import crontab
from database import get_bookings_for_reminder, mark_reminder_sent, cleanup_old_bookings
from bot import send_reminder

# Настройка логирования
logger = logging.getLogger(__name__)

# Настройка Celery
REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379/0')
celery_app = Celery('beauty_salon_bot', broker=REDIS_URL, backend=REDIS_URL)

# Конфигурация Celery
celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='Europe/Moscow',
    enable_utc=True,
    beat_schedule={
        'send-reminders': {
            'task': 'celery_tasks.send_reminders_task',
            'schedule': crontab(hour=18, minute=0),  # Каждый день в 18:00
        },
        'cleanup-old-bookings': {
            'task': 'celery_tasks.cleanup_task',
            'schedule': crontab(hour=2, minute=0),  # Каждый день в 02:00
        },
    }
)


def setup_celery(app):
    """Настройка Celery для Flask приложения"""
    celery_app.conf.update(app.config)

    class ContextTask(celery_app.Task):
        """Make celery tasks work with Flask app context."""

        def __call__(self, *args, **kwargs):
            with app.app_context():
                return self.run(*args, **kwargs)

    celery_app.Task = ContextTask
    return celery_app


@celery_app.task
def send_reminders_task():
    """Задача отправки напоминаний о записях"""
    try:
        logger.info("Начинаем отправку напоминаний...")

        # Получаем записи для напоминаний
        bookings = get_bookings_for_reminder()

        if not bookings:
            logger.info("Нет записей для отправки напоминаний")
            return {'status': 'success', 'reminders_sent': 0}

        sent_count = 0
        failed_count = 0

        # Отправляем напоминания
        for booking in bookings:
            try:
                # Создаем асинхронную задачу для отправки
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)

                success = loop.run_until_complete(
                    send_reminder(booking['telegram_id'], booking)
                )

                loop.close()

                if success:
                    # Отмечаем что напоминание отправлено
                    mark_reminder_sent(booking['id'])
                    sent_count += 1
                    logger.info(
                        f"Напоминание отправлено для записи #{booking['id']}")
                else:
                    failed_count += 1
                    logger.warning(
                        f"Не удалось отправить напоминание для записи #{booking['id']}")

            except Exception as e:
                failed_count += 1
                logger.error(
                    f"Ошибка отправки напоминания для записи #{booking['id']}: {e}")

        result = {
            'status': 'completed',
            'total_bookings': len(bookings),
            'reminders_sent': sent_count,
            'failed_count': failed_count,
            'timestamp': datetime.utcnow().isoformat()
        }

        logger.info(f"Отправка напоминаний завершена: {result}")
        return result

    except Exception as e:
        logger.error(f"Критическая ошибка в задаче отправки напоминаний: {e}")
        return {
            'status': 'error',
            'error': str(e),
            'timestamp': datetime.utcnow().isoformat()
        }


@celery_app.task
def cleanup_task():
    """Задача очистки старых записей"""
    try:
        logger.info("Начинаем очистку старых записей...")

        # Удаляем записи старше 30 дней
        deleted_count = cleanup_old_bookings(days=30)

        result = {
            'status': 'completed',
            'deleted_count': deleted_count,
            'timestamp': datetime.utcnow().isoformat()
        }

        logger.info(f"Очистка завершена: {result}")
        return result

    except Exception as e:
        logger.error(f"Ошибка в задаче очистки: {e}")
        return {
            'status': 'error',
            'error': str(e),
            'timestamp': datetime.utcnow().isoformat()
        }


@celery_app.task
def send_immediate_reminder(booking_id: int, telegram_id: int):
    """Отправка немедленного напоминания (для тестирования)"""
    try:
        from database import get_db_session, Booking

        with get_db_session() as session:
            booking = session.query(Booking).filter(
                Booking.id == booking_id,
                Booking.telegram_id == telegram_id
            ).first()

            if not booking:
                logger.error(f"Запись #{booking_id} не найдена")
                return {'status': 'error', 'message': 'Booking not found'}

            booking_info = {
                'id': booking.id,
                'telegram_id': booking.telegram_id,
                'name': booking.name,
                'service': booking.service,
                'booking_date': booking.booking_date,
                'booking_time': booking.booking_time,
                'price': booking.price
            }

            # Отправляем напоминание
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

            success = loop.run_until_complete(
                send_reminder(telegram_id, booking_info)
            )

            loop.close()

            if success:
                mark_reminder_sent(booking_id)
                logger.info(
                    f"Немедленное напоминание отправлено для записи #{booking_id}")
                return {'status': 'success', 'message': 'Reminder sent'}
            else:
                logger.warning(
                    f"Не удалось отправить немедленное напоминание для записи #{booking_id}")
                return {'status': 'error', 'message': 'Failed to send reminder'}

    except Exception as e:
        logger.error(f"Ошибка отправки немедленного напоминания: {e}")
        return {'status': 'error', 'error': str(e)}


@celery_app.task
def test_task():
    """Тестовая задача для проверки работы Celery"""
    logger.info("Тестовая задача выполнена успешно")
    return {
        'status': 'success',
        'message': 'Test task completed',
        'timestamp': datetime.utcnow().isoformat()
    }


# Команды для управления Celery
def start_celery_worker():
    """Запуск Celery worker"""
    celery_app.worker_main(['worker', '--loglevel=info'])


def start_celery_beat():
    """Запуск Celery beat (планировщик)"""
    celery_app.control.purge()  # Очищаем очередь
    celery_app.start(['beat', '--loglevel=info'])


if __name__ == '__main__':
    # Для тестирования задач
    import sys

    if len(sys.argv) > 1:
        command = sys.argv[1]

        if command == 'worker':
            start_celery_worker()
        elif command == 'beat':
            start_celery_beat()
        elif command == 'test':
            result = test_task.delay()
            print(f"Test task result: {result.get()}")
        elif command == 'reminders':
            result = send_reminders_task.delay()
            print(f"Reminders task result: {result.get()}")
        elif command == 'cleanup':
            result = cleanup_task.delay()
            print(f"Cleanup task result: {result.get()}")
        else:
            print("Available commands: worker, beat, test, reminders, cleanup")
    else:
        print(
            "Usage: python celery_tasks.py [worker|beat|test|reminders|cleanup]")
