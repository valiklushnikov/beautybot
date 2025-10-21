# 💅 Telegram-бот салона красоты "Belle Vie"

Автоматизированная система записи клиентов с напоминаниями о визитах.

## 🎯 Функциональность

- ✅ **Прием заявок** - пошаговый диалог для записи на услуги
- 📅 **Управление записями** - просмотр и отмена записей
- 💌 **Автоматические напоминания** - уведомления за день до визита
- 📊 **Статистика** - отслеживание записей и клиентов
- 🔧 **Административные функции** - управление через веб-интерфейс

## 🛠 Технологии

- **Python 3.8+**
- **aiogram 3.2.0** - Telegram Bot API
- **Flask 2.3.3** - веб-сервер для вебхуков
- **SQLAlchemy 2.0.21** - ORM для работы с базой данных
- **PostgreSQL** - основная база данных
- **Celery 5.3.1** - фоновые задачи
- **Redis** - брокер сообщений для Celery
- **ngrok** - туннель для локальной разработки

## 📋 Услуги салона

- 💇‍♀️ Стрижка (1500 ₽, 60 мин)
- 💅 Маникюр (2000 ₽, 90 мин)
- 💆‍♀️ Массаж (2500 ₽, 60 мин)
- 🎨 Окрашивание (3500 ₽, 120 мин)
- ✨ Макияж (2000 ₽, 90 мин)

## 🚀 Быстрый старт

### 1. Установка зависимостей

```bash
# Клонируйте репозиторий
git clone <repository-url>
cd beauty-salon-bot

# Создайте виртуальное окружение
python -m venv venv
source venv/bin/activate  # Linux/Mac
# или
venv\\Scripts\\activate  # Windows

# Установите зависимости
pip install -r requirements.txt
```

### 2. Настройка базы данных

```bash
# Установите PostgreSQL
# Ubuntu/Debian:
sudo apt-get install postgresql postgresql-contrib

# macOS:
brew install postgresql

# Windows: скачайте с https://www.postgresql.org/download/

# Создайте базу данных
sudo -u postgres psql
CREATE DATABASE beauty_salon_bot;
CREATE USER salon_user WITH PASSWORD 'your_password';
GRANT ALL PRIVILEGES ON DATABASE beauty_salon_bot TO salon_user;
\\q
```

### 3. Настройка Redis

```bash
# Ubuntu/Debian:
sudo apt-get install redis-server

# macOS:
brew install redis

# Windows: скачайте с https://redis.io/download

# Запустите Redis
redis-server
```

### 4. Настройка переменных окружения

```bash
# Скопируйте файл с примерами
cp env.example .env

# Отредактируйте .env файл
nano .env
```

Обязательно укажите:

- `BOT_TOKEN` - токен вашего бота от @BotFather
- `DATABASE_URL` - строка подключения к PostgreSQL
- `REDIS_URL` - строка подключения к Redis

### 5. Создание Telegram-бота

1. Найдите @BotFather в Telegram
2. Отправьте команду `/newbot`
3. Следуйте инструкциям для создания бота
4. Скопируйте полученный токен в файл `.env`

### 6. Запуск системы

#### Вариант 1: С ngrok (рекомендуется для разработки)

```bash
# Терминал 1: Запуск Flask сервера
python app.py

# Терминал 2: Запуск Celery worker
celery -A celery_tasks worker --loglevel=info

# Терминал 3: Запуск Celery beat (планировщик)
celery -A celery_tasks beat --loglevel=info
```

#### Вариант 2: Без ngrok (для продакшена)

```bash
# Установите вебхук вручную
curl -X POST "https://api.telegram.org/bot<YOUR_BOT_TOKEN>/setWebhook" \
     -H "Content-Type: application/json" \
     -d '{"url": "https://yourdomain.com/webhook/<YOUR_BOT_TOKEN>"}'

# Запустите сервисы
python app.py
celery -A celery_tasks worker --loglevel=info
celery -A celery_tasks beat --loglevel=info
```

## 📱 Использование бота

### Для клиентов:

1. **Начало работы**: Отправьте `/start` боту
2. **Запись на услугу**: Нажмите "💅 Записаться"
3. **Просмотр записей**: Нажмите "📅 Мои записи"
4. **Контакты салона**: Нажмите "ℹ️ Контакты"

### Процесс записи:

1. Введите ваше имя (если не указано в Telegram)
2. Выберите услугу из списка
3. Укажите дату в формате ДД.ММ.ГГГГ
4. Укажите время в формате ЧЧ:ММ
5. Подтвердите запись

## 🔧 Административные функции

### Веб-интерфейс

Доступны следующие эндпоинты:

- `GET /` - статус системы
- `GET /health` - проверка здоровья сервисов
- `GET /stats` - статистика записей
- `POST /cleanup` - очистка старых записей
- `GET /webhook_info` - информация о вебхуке
- `POST /set_webhook` - установка вебхука
- `POST /delete_webhook` - удаление вебхука

### Примеры запросов:

```bash
# Получить статистику
curl http://localhost:5000/stats

# Очистить записи старше 30 дней
curl -X POST http://localhost:5000/cleanup \
     -H "Content-Type: application/json" \
     -d '{"days": 30}'

# Получить информацию о вебхуке
curl http://localhost:5000/webhook_info
```

## 📊 Мониторинг и логирование

### Логи

Все действия записываются в файл `bot.log`:

```bash
# Просмотр логов в реальном времени
tail -f bot.log

# Поиск ошибок
grep "ERROR" bot.log
```

### Celery мониторинг

```bash
# Просмотр активных задач
celery -A celery_tasks inspect active

# Просмотр статистики
celery -A celery_tasks inspect stats

# Очистка очереди
celery -A celery_tasks purge
```

## 🐛 Устранение неполадок

### Частые проблемы:

1. **Бот не отвечает**

   - Проверьте токен бота в `.env`
   - Убедитесь что вебхук установлен: `curl http://localhost:5000/webhook_info`

2. **Ошибки базы данных**

   - Проверьте подключение к PostgreSQL
   - Убедитесь что база данных создана и пользователь имеет права

3. **Напоминания не отправляются**

   - Проверьте работу Redis
   - Убедитесь что Celery worker запущен
   - Проверьте логи: `grep "reminder" bot.log`

4. **ngrok не работает**
   - Получите бесплатный токен на https://ngrok.com/
   - Добавьте токен в `.env`: `NGROK_AUTH_TOKEN=your_token`

### Полезные команды:

```bash
# Тест подключения к базе данных
python -c "from database import init_database; init_database()"

# Тест Celery задач
python celery_tasks.py test

# Ручная отправка напоминаний
python celery_tasks.py reminders

# Очистка старых записей
python celery_tasks.py cleanup
```

## 🔒 Безопасность

- Используйте сильные пароли для базы данных
- Не коммитьте файл `.env` в репозиторий
- Регулярно обновляйте зависимости
- Используйте HTTPS в продакшене
- Ограничьте доступ к административным эндпоинтам

## 📈 Масштабирование

### Для высоких нагрузок:

1. **База данных**: Используйте connection pooling
2. **Redis**: Настройте кластер Redis
3. **Celery**: Запустите несколько worker'ов
4. **Flask**: Используйте Gunicorn с несколькими процессами

### Пример конфигурации Gunicorn:

```bash
gunicorn -w 4 -b 0.0.0.0:5000 app:app
```

## 🤝 Разработка

### Структура проекта:

```
beauty-salon-bot/
├── app.py              # Flask приложение
├── bot.py              # Логика Telegram бота
├── database.py         # Модели и функции БД
├── celery_tasks.py     # Фоновые задачи
├── requirements.txt    # Зависимости
├── env.example         # Пример переменных окружения
├── README.md          # Документация
└── bot.log            # Логи (создается автоматически)
```

### Добавление новых функций:

1. **Новые услуги**: Отредактируйте словарь `SERVICES` в `bot.py`
2. **Новые команды**: Добавьте обработчики в `bot.py`
3. **Новые задачи**: Создайте функции в `celery_tasks.py`
4. **Новые эндпоинты**: Добавьте маршруты в `app.py`

## 📞 Поддержка

При возникновении проблем:

1. Проверьте логи в файле `bot.log`
2. Убедитесь что все сервисы запущены
3. Проверьте настройки в файле `.env`
4. Обратитесь к документации используемых библиотек

## 📄 Лицензия

MIT License - используйте свободно для коммерческих и некоммерческих проектов.

---

**Удачного использования! 💖**

_Создано для салона красоты Belle Vie_
