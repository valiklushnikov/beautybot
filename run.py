#!/usr/bin/env python3
"""
Скрипт для запуска Telegram-бота салона красоты Belle Vie
Запускает все необходимые компоненты системы
"""

import os
import sys
import subprocess
import time
import signal
import logging
from pathlib import Path

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class BeautySalonBotLauncher:
    def __init__(self):
        self.processes = []
        self.project_dir = Path(__file__).parent

    def check_dependencies(self):
        """Проверка наличия необходимых зависимостей"""
        logger.info("🔍 Проверка зависимостей...")

        # Проверяем Python версию
        if sys.version_info < (3, 8):
            logger.error("❌ Требуется Python 3.8 или выше")
            return False

        # Проверяем наличие файлов
        required_files = [
            'app.py', 'bot.py', 'database.py', 'celery_tasks.py',
            'requirements.txt', 'env.example'
        ]

        for file in required_files:
            if not (self.project_dir / file).exists():
                logger.error(f"❌ Отсутствует файл: {file}")
                return False

        logger.info("✅ Все файлы найдены")
        return True

    def check_environment(self):
        """Проверка переменных окружения"""
        logger.info("🔧 Проверка переменных окружения...")

        # Проверяем наличие .env файла
        env_file = self.project_dir / '.env'
        if not env_file.exists():
            logger.warning("⚠️ Файл .env не найден")
            logger.info(
                "💡 Скопируйте env.example в .env и настройте переменные")
            return False

        # Загружаем переменные окружения
        from dotenv import load_dotenv
        load_dotenv(env_file)

        # Проверяем обязательные переменные
        required_vars = ['BOT_TOKEN', 'DATABASE_URL', 'REDIS_URL']
        missing_vars = []

        for var in required_vars:
            if not os.getenv(var):
                missing_vars.append(var)

        if missing_vars:
            logger.error(
                f"❌ Отсутствуют переменные окружения: {', '.join(missing_vars)}")
            return False

        logger.info("✅ Переменные окружения настроены")
        return True

    def install_dependencies(self):
        """Установка зависимостей"""
        logger.info("📦 Установка зависимостей...")

        try:
            subprocess.run([
                sys.executable, '-m', 'pip', 'install', '-r', 'requirements.txt'
            ], check=True, cwd=self.project_dir)
            logger.info("✅ Зависимости установлены")
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"❌ Ошибка установки зависимостей: {e}")
            return False

    def start_redis(self):
        """Запуск Redis (если доступен)"""
        logger.info("🔴 Проверка Redis...")

        try:
            import redis
            r = redis.Redis.from_url(os.getenv('REDIS_URL'))
            r.ping()
            logger.info("✅ Redis доступен")
            return True
        except Exception as e:
            logger.error(f"❌ Redis недоступен: {e}")
            logger.info("💡 Убедитесь что Redis запущен: redis-server")
            return False

    def start_celery_worker(self):
        """Запуск Celery worker"""
        logger.info("👷 Запуск Celery worker...")

        try:
            process = subprocess.Popen([
                sys.executable, '-m', 'celery', '-A', 'celery_tasks',
                'worker', '--loglevel=info'
            ], cwd=self.project_dir)

            self.processes.append(('Celery Worker', process))
            logger.info("✅ Celery worker запущен")
            return True
        except Exception as e:
            logger.error(f"❌ Ошибка запуска Celery worker: {e}")
            return False

    def start_celery_beat(self):
        """Запуск Celery beat (планировщик)"""
        logger.info("⏰ Запуск Celery beat...")

        try:
            process = subprocess.Popen([
                sys.executable, '-m', 'celery', '-A', 'celery_tasks',
                'beat', '--loglevel=info'
            ], cwd=self.project_dir)

            self.processes.append(('Celery Beat', process))
            logger.info("✅ Celery beat запущен")
            return True
        except Exception as e:
            logger.error(f"❌ Ошибка запуска Celery beat: {e}")
            return False

    def start_flask_app(self):
        """Запуск Flask приложения"""
        logger.info("🌐 Запуск Flask приложения...")

        try:
            process = subprocess.Popen([
                sys.executable, 'app.py'
            ], cwd=self.project_dir)

            self.processes.append(('Flask App', process))
            logger.info("✅ Flask приложение запущено")
            return True
        except Exception as e:
            logger.error(f"❌ Ошибка запуска Flask приложения: {e}")
            return False

    def wait_for_processes(self):
        """Ожидание завершения процессов"""
        logger.info("🚀 Все компоненты запущены!")
        logger.info("📱 Бот готов к работе!")
        logger.info("💡 Нажмите Ctrl+C для остановки")

        try:
            while True:
                time.sleep(1)

                # Проверяем статус процессов
                for name, process in self.processes:
                    if process.poll() is not None:
                        logger.error(f"❌ Процесс {name} завершился неожиданно")
                        return False

        except KeyboardInterrupt:
            logger.info("🛑 Получен сигнал остановки...")
            return True

    def stop_processes(self):
        """Остановка всех процессов"""
        logger.info("🛑 Остановка процессов...")

        for name, process in self.processes:
            try:
                logger.info(f"⏹️ Остановка {name}...")
                process.terminate()
                process.wait(timeout=5)
                logger.info(f"✅ {name} остановлен")
            except subprocess.TimeoutExpired:
                logger.warning(f"⚠️ Принудительная остановка {name}...")
                process.kill()
            except Exception as e:
                logger.error(f"❌ Ошибка остановки {name}: {e}")

    def run(self):
        """Основной метод запуска"""
        logger.info("💅 Запуск Telegram-бота салона красоты Belle Vie")
        logger.info("=" * 60)

        # Проверки
        if not self.check_dependencies():
            return False

        if not self.check_environment():
            return False

        if not self.start_redis():
            return False

        # Установка зависимостей
        if not self.install_dependencies():
            return False

        # Запуск компонентов
        if not self.start_celery_worker():
            return False

        if not self.start_celery_beat():
            return False

        if not self.start_flask_app():
            return False

        # Ожидание
        success = self.wait_for_processes()

        # Остановка
        self.stop_processes()

        if success:
            logger.info("✅ Система корректно остановлена")
        else:
            logger.error("❌ Система завершилась с ошибками")

        return success


def signal_handler(signum, frame):
    """Обработчик сигналов"""
    logger.info("🛑 Получен сигнал остановки...")
    sys.exit(0)


def main():
    """Главная функция"""
    # Регистрируем обработчики сигналов
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    launcher = BeautySalonBotLauncher()

    try:
        success = launcher.run()
        sys.exit(0 if success else 1)
    except Exception as e:
        logger.error(f"❌ Критическая ошибка: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
