# 1. Берем легкий образ Python
FROM python:3.13-slim

# 2. Устанавливаем рабочую директорию внутри контейнера
WORKDIR /app

# 3. Копируем список зависимостей
COPY requirements.txt .

# 4. Устанавливаем библиотеки (включая asyncpg для PostgreSQL)
RUN pip install --no-cache-dir -r requirements.txt

# 5. Копируем весь остальной код проекта в контейнер
COPY . .

# 6. Команда для запуска бота (замените main.py на ваш файл)
CMD ["python", "main.py"]
