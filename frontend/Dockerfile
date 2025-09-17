# --- ЭТАП 1: Сборка (Build Stage) ---
FROM node:20-alpine

# Устанавливаем wget для healthcheck
RUN apk add --no-cache wget

# Устанавливаем рабочую директорию
WORKDIR /app

# Копируем package.json и package-lock.json для установки зависимостей
COPY package*.json ./

# Устанавливаем зависимости проекта
RUN npm install

# Копируем все исходные файлы фронтенда
COPY . .

# Устанавливаем переменные окружения для сборки
ARG VITE_WS_URL=ws://localhost:8000
ENV VITE_WS_URL=$VITE_WS_URL

# Собираем production-версию приложения
RUN npm run build

# --- ЭТАП 2: Запуск с помощью сервера Vite ---
EXPOSE 8005

# ❗️ Запускаем встроенный сервер Vite для предпросмотра.
# Флаг --host 0.0.0.0 обязателен, чтобы сервер был доступен извне контейнера.
CMD ["npm", "run", "preview", "--", "--host", "0.0.0.0", "--port", "8005"]

