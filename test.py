#!/usr/bin/env python3
"""
Скрипт для тестирования Telegram-бота салона красоты Belle Vie
"""

import os
import sys
import asyncio
import logging
from datetime import datetime, timedelta

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def test_database():
    """Тест подключения к базе данных"""
    logger.info("🗄️ Тестирование базы данных...")

    try:
        from database import init_database, get_statistics, create_booking, get_user_bookings

        # Инициализация
        if not init_database():
            logger.error("❌ Ошибка инициализации базы данных")
            return False

        # Получение статистики
        stats = get_statistics()
        logger.info(f"📊 Статистика: {stats}")

        # Тест создания записи
        test_booking_id = create_booking(
            user_id=999999,
            name="Тестовый пользователь",
            service="💇‍♀️ Стрижка",
            booking_date=(datetime.now() + timedelta(days=1)
                          ).strftime('%Y-%m-%d'),
            booking_time="14:00",
            price=1500,
            telegram_id=999999
        )

        logger.info(f"✅ Тестовая запись создана: #{test_booking_id}")

        # Получение записей пользователя
        bookings = get_user_bookings(999999)
        logger.info(f"📅 Записи пользователя: {len(bookings)}")

        return True

    except Exception as e:
        logger.error(f"❌ Ошибка тестирования базы данных: {e}")
        return False


def test_celery():
    """Тест Celery задач"""
    logger.info("👷 Тестирование Celery...")

    try:
        from celery_tasks import test_task, send_reminders_task

        # Тестовая задача
        result = test_task.delay()
        test_result = result.get(timeout=10)
        logger.info(f"✅ Тестовая задача выполнена: {test_result}")

        # Задача отправки напоминаний
        reminder_result = send_reminders_task.delay()
        reminder_data = reminder_result.get(timeout=30)
        logger.info(f"✅ Задача напоминаний выполнена: {reminder_data}")

        return True

    except Exception as e:
        logger.error(f"❌ Ошибка тестирования Celery: {e}")
        return False


def test_bot():
    """Тест бота"""
    logger.info("🤖 Тестирование бота...")

    try:
        from bot import bot, SERVICES

        # Проверка токена
        if not os.getenv('BOT_TOKEN') or os.getenv('BOT_TOKEN') == 'YOUR_BOT_TOKEN_HERE':
            logger.warning("⚠️ Токен бота не настроен")
            return False

        # Проверка услуг
        logger.info(f"💅 Доступные услуги: {list(SERVICES.keys())}")

        # Проверка вебхука
        webhook_info = asyncio.run(bot.get_webhook_info())
        logger.info(f"🔗 Информация о вебхуке: {webhook_info.url}")

        return True

    except Exception as e:
        logger.error(f"❌ Ошибка тестирования бота: {e}")
        return False


def test_environment():
    """Тест переменных окружения"""
    logger.info("🔧 Тестирование переменных окружения...")

    required_vars = {
        'BOT_TOKEN': 'Токен Telegram бота',
        'DATABASE_URL': 'URL базы данных PostgreSQL',
        'REDIS_URL': 'URL Redis сервера'
    }

    missing_vars = []

    for var, description in required_vars.items():
        value = os.getenv(var)
        if not value or value == f'YOUR_{var}_HERE':
            missing_vars.append(f"{var} ({description})")
        else:
            logger.info(f"✅ {var}: настроен")

    if missing_vars:
        logger.error(f"❌ Отсутствуют переменные: {', '.join(missing_vars)}")
        return False

    return True


def test_redis():
    """Тест подключения к Redis"""
    logger.info("🔴 Тестирование Redis...")

    try:
        import redis
        r = redis.Redis.from_url(os.getenv('REDIS_URL'))
        r.ping()
        logger.info("✅ Redis доступен")
        return True
    except Exception as e:
        logger.error(f"❌ Redis недоступен: {e}")
        return False


def run_all_tests():
    """Запуск всех тестов"""
    logger.info("🧪 Запуск тестов системы...")
    logger.info("=" * 50)

    tests = [
        ("Переменные окружения", test_environment),
        ("Redis", test_redis),
        ("База данных", test_database),
        ("Celery", test_celery),
        ("Бот", test_bot)
    ]

    results = []

    for test_name, test_func in tests:
        logger.info(f"\n🔍 {test_name}...")
        try:
            result = test_func()
            results.append((test_name, result))
            if result:
                logger.info(f"✅ {test_name}: ПРОЙДЕН")
            else:
                logger.error(f"❌ {test_name}: ПРОВАЛЕН")
        except Exception as e:
            logger.error(f"❌ {test_name}: ОШИБКА - {e}")
            results.append((test_name, False))

    # Итоги
    logger.info("\n" + "=" * 50)
    logger.info("📊 РЕЗУЛЬТАТЫ ТЕСТИРОВАНИЯ:")

    passed = 0
    total = len(results)

    for test_name, result in results:
        status = "✅ ПРОЙДЕН" if result else "❌ ПРОВАЛЕН"
        logger.info(f"  {test_name}: {status}")
        if result:
            passed += 1

    logger.info(f"\n🎯 Итого: {passed}/{total} тестов пройдено")

    if passed == total:
        logger.info("🎉 Все тесты пройдены! Система готова к работе!")
        return True
    else:
        logger.error("⚠️ Некоторые тесты провалены. Проверьте настройки.")
        return False


def main():
    """Главная функция"""
    if len(sys.argv) > 1:
        test_name = sys.argv[1].lower()

        if test_name == 'env':
            test_environment()
        elif test_name == 'redis':
            test_redis()
        elif test_name == 'db':
            test_database()
        elif test_name == 'celery':
            test_celery()
        elif test_name == 'bot':
            test_bot()
        else:
            print("Доступные тесты: env, redis, db, celery, bot")
    else:
        run_all_tests()


if __name__ == '__main__':
    main()
