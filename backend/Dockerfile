FROM python:3.12-slim

WORKDIR /app
ENV PYTHONPATH=/app

# Установим curl, build-essential и portaudio-dev для pyaudio
RUN apt-get update && apt-get install -y \
    curl \
    build-essential \
    portaudio19-dev \
    && rm -rf /var/lib/apt/lists/*

# Копируем все файлы backend в контейнер
COPY . ./backend

# Устанавливаем зависимости
RUN pip install --no-cache-dir -r backend/requirements.txt

EXPOSE 8000

CMD ["python", "backend/src/main.py"]

#FROM python:3.12-slim
#
#WORKDIR /app
#ENV PYTHONPATH=/app
#
## Установим curl (для healthcheck)
#RUN apt-get update && apt-get install -y curl && rm -rf /var/lib/apt/lists/*
#
## Копируем текущую папку в контейнер как backend
#COPY . ./backend
#
## Устанавливаем зависимости
#RUN pip install --no-cache-dir -r backend/requirements.txt
#
#EXPOSE 8000
#
## Запуск main.py
#CMD ["python", "backend/src/main.py"]