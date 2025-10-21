import os
import asyncio
import logging
from flask import Flask, request, jsonify
from aiogram.types import Update
from bot import bot, dp
from celery_tasks import setup_celery
from database import init_database, get_statistics, cleanup_old_bookings

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Создание Flask приложения
app = Flask(__name__)

# Настройка Celery
celery = setup_celery(app)

# Webhook путь
WEBHOOK_PATH = f"/webhook/{os.getenv('BOT_TOKEN', 'YOUR_BOT_TOKEN_HERE')}"
WEBHOOK_URL = None  # Будет установлен при запуске через ngrok


@app.route('/')
def index():
    """Главная страница"""
    return jsonify({
        'status': 'ok',
        'bot': 'Belle Vie Beauty Salon Bot',
        'version': '1.0.0'
    })


@app.route('/health')
def health():
    """Проверка здоровья сервиса"""
    try:
        stats = get_statistics()
        return jsonify({
            'status': 'healthy',
            'database': 'connected',
            'statistics': stats
        })
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return jsonify({
            'status': 'unhealthy',
            'error': str(e)
        }), 500


@app.route(WEBHOOK_PATH, methods=['POST'])
def webhook():
    """Обработчик вебхуков от Telegram"""
    if request.headers.get('content-type') == 'application/json':
        try:
            json_data = request.get_json()
            update = Update(**json_data)

            # Запускаем обработку в асинхронном контексте
            asyncio.run(dp.feed_update(bot, update))

            return jsonify({'ok': True})
        except Exception as e:
            logger.error(f"Ошибка обработки вебхука: {e}")
            return jsonify({'ok': False, 'error': str(e)}), 500
    else:
        return jsonify({'error': 'Invalid content type'}), 400


@app.route('/set_webhook', methods=['POST'])
def set_webhook_route():
    """Установка вебхука (для использования с ngrok)"""
    data = request.get_json()
    webhook_url = data.get('url')

    if not webhook_url:
        return jsonify({'error': 'URL not provided'}), 400

    try:
        result = asyncio.run(set_webhook(webhook_url))
        return jsonify({
            'success': result,
            'webhook_url': webhook_url
        })
    except Exception as e:
        logger.error(f"Ошибка установки вебхука: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/webhook_info')
def webhook_info():
    """Информация о текущем вебхуке"""
    try:
        info = asyncio.run(bot.get_webhook_info())
        return jsonify({
            'url': info.url,
            'has_custom_certificate': info.has_custom_certificate,
            'pending_update_count': info.pending_update_count,
            'last_error_date': info.last_error_date,
            'last_error_message': info.last_error_message,
            'max_connections': info.max_connections
        })
    except Exception as e:
        logger.error(f"Ошибка получения информации о вебхуке: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/delete_webhook', methods=['POST'])
def delete_webhook_route():
    """Удаление вебхука"""
    try:
        asyncio.run(bot.delete_webhook())
        return jsonify({'success': True, 'message': 'Webhook deleted'})
    except Exception as e:
        logger.error(f"Ошибка удаления вебхука: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/stats')
def stats():
    """Статистика бота"""
    try:
        stats_data = get_statistics()
        return jsonify(stats_data)
    except Exception as e:
        logger.error(f"Ошибка получения статистики: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/cleanup', methods=['POST'])
def cleanup():
    """Очистка старых записей"""
    try:
        days = request.json.get('days', 30) if request.json else 30
        deleted = cleanup_old_bookings(days)
        return jsonify({
            'success': True,
            'deleted_count': deleted
        })
    except Exception as e:
        logger.error(f"Ошибка очистки: {e}")
        return jsonify({'error': str(e)}), 500


async def set_webhook(webhook_url: str) -> bool:
    """Установка вебхука"""
    try:
        full_url = f"{webhook_url}{WEBHOOK_PATH}"
        await bot.set_webhook(
            url=full_url,
            drop_pending_updates=True,
            allowed_updates=['message', 'callback_query']
        )
        logger.info(f"Вебхук установлен: {full_url}")
        return True
    except Exception as e:
        logger.error(f"Ошибка установки вебхука: {e}")
        return False


async def remove_webhook():
    """Удаление вебхука"""
    try:
        await bot.delete_webhook()
        logger.info("Вебхук удалён")
    except Exception as e:
        logger.error(f"Ошибка удаления вебхука: {e}")


def run_with_ngrok():
    """Запуск с ngrok"""
    try:
        from pyngrok import ngrok

        # Получаем порт из переменной окружения или используем 5000
        port = int(os.getenv('PORT', 5000))

        # Останавливаем все существующие туннели
        ngrok.kill()

        # Создаём HTTPS туннель
        public_url = ngrok.connect(port, bind_tls=True)
        logger.info(f"🌐 Ngrok туннель создан: {public_url}")

        # Устанавливаем вебхук
        webhook_url = public_url.replace('http://', 'https://')
        asyncio.run(set_webhook(webhook_url))

        logger.info(f"✅ Вебхук установлен успешно!")
        logger.info(f"📱 Бот готов к работе!")

        return public_url

    except ImportError:
        logger.error("pyngrok не установлен. Установите: pip install pyngrok")
        return None
    except Exception as e:
        logger.error(f"Ошибка запуска ngrok: {e}")
        return None


if __name__ == '__main__':
    import sys

    port = int(os.getenv('PORT', 5000))
    use_ngrok = os.getenv('USE_NGROK', 'true').lower() == 'true'

    logger.info("🚀 Запуск Flask-сервера...")
    logger.info(f"📍 Порт: {port}")

    # Инициализация базы данных
    logger.info("🗄️ Инициализация базы данных...")
    if init_database():
        logger.info("✅ База данных инициализирована успешно")
    else:
        logger.error("❌ Ошибка инициализации базы данных")
        sys.exit(1)

    if use_ngrok:
        logger.info("🔧 Настройка ngrok туннеля...")
        public_url = run_with_ngrok()
        if public_url:
            logger.info(f"✨ Публичный URL: {public_url}")
        else:
            logger.warning("⚠️ Не удалось создать ngrok туннель")
            logger.info("💡 Используйте ручную установку вебхука")
    else:
        logger.info("ℹ️ Ngrok отключён. Установите вебхук вручную.")

    # Запуск Flask
    app.run(
        host='0.0.0.0',
        port=port,
        debug=False
    )
