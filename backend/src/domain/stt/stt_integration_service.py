import os
import time
from datetime import datetime
from typing import Optional
import openai
from dotenv import load_dotenv
from backend.src.domain.logger.logger import get_logger

load_dotenv()

logger = get_logger(__name__)


class STTIntegrationService:
    """Сервис для интеграции STT с WebSocket обработчиками и OpenAI Assistant"""

    def __init__(self):
        self._openai_client = None
        self.transcription_buffer = {}  # client_id -> accumulated text
        self.last_process_time = {}  # client_id -> timestamp
        self.client_threads = {}  # client_id -> thread_id
        self.assistant_id = os.environ.get("OPENAI_ASSISTANT_ID")
        if not self.assistant_id:
            raise ValueError("OPENAI_ASSISTANT environment variable is required")

    @property
    def openai_client(self):
        """Ленивая инициализация OpenAI клиента"""
        if self._openai_client is None:
            api_key = os.environ.get("OPENAI_API_KEY")
            if not api_key:
                raise ValueError("OPENAI_API_KEY environment variable is required")

            # Настройка прокси для VPN
            http_proxy = os.environ.get("HTTP_PROXY")
            https_proxy = os.environ.get("HTTPS_PROXY")

            if http_proxy or https_proxy:
                import httpx

                proxy_url = http_proxy or https_proxy
                http_client = httpx.Client(proxy=proxy_url)
                self._openai_client = openai.OpenAI(
                    api_key=api_key, http_client=http_client
                )
            else:
                self._openai_client = openai.OpenAI(api_key=api_key)
        return self._openai_client

    @openai_client.setter
    def openai_client(self, value):
        """Сеттер для тестов"""
        self._openai_client = value

    def start_session(self, client_id: str) -> None:
        """Начать сессию STT для клиента"""
        logger.info(f"🎆 Начало сессии для клиента: {client_id}")

        # Создаем пустой буфер для транскрипции
        self.transcription_buffer[client_id] = ""
        self.last_process_time[client_id] = time.time()

        logger.info(f"📄 Пустой буфер создан для {client_id}")

        # Создаем новый thread для клиента
        try:
            thread = self.openai_client.beta.threads.create()
            self.client_threads[client_id] = thread.id
        except Exception as e:
            print(f"Ошибка создания thread для клиента {client_id}: {e}")

    def stop_session(self, client_id: str) -> None:
        """Остановить сессию STT для клиента"""
        if client_id in self.transcription_buffer:
            del self.transcription_buffer[client_id]
        if client_id in self.last_process_time:
            del self.last_process_time[client_id]
        if client_id in self.client_threads:
            # Оставляем thread для истории, просто удаляем из активных
            del self.client_threads[client_id]

    def add_transcription(self, client_id: str, text: str) -> None:
        """Добавить текст транскрипции в буфер клиента"""
        if client_id in self.transcription_buffer:
            old_length = len(self.transcription_buffer[client_id])
            self.transcription_buffer[client_id] += " " + text
            new_length = len(self.transcription_buffer[client_id])
            logger.info(
                f"➕ Текст добавлен для {client_id}: +{len(text)} симв. (было {old_length}, стало {new_length})"
            )
            logger.debug(f"Добавленный текст: '{text}'")
        else:
            logger.warning(
                f"⚠️ Попытка добавить текст для несуществующего клиента: {client_id}"
            )

    def get_accumulated_text(self, client_id: str) -> str:
        """Получить накопленный текст для клиента"""
        return self.transcription_buffer.get(client_id, "")

    def clear_buffer(self, client_id: str) -> None:
        """Очистить буфер транскрипции для клиента"""
        if client_id in self.transcription_buffer:
            self.transcription_buffer[client_id] = ""

    async def process_with_openai(
        self, client_id: str, urgent: bool = False
    ) -> Optional[str]:
        """Обработать накопленную транскрипцию через OpenAI Assistant"""
        text = self.get_accumulated_text(client_id)

        logger.info(
            f"🤖 Обработка для {client_id} ({'URGENT' if urgent else 'NORMAL'}): {len(text)} символов"
        )
        logger.debug(
            f"Отправляемый текст: '{text[:100]}{'...' if len(text) > 100 else ''}'"
        )

        if not text.strip():
            logger.warning(f"⚠️ Пустой буфер для {client_id}")
            return None

        # Получаем thread_id для клиента
        thread_id = self.client_threads.get(client_id)
        if not thread_id:
            print(f"Не найден thread для клиента {client_id}")
            return None

        try:
            # Добавляем сообщение в thread
            message_content = text
            if urgent:
                message_content = f"СРОЧНО: {text}"

            message = self.openai_client.beta.threads.messages.create(
                thread_id=thread_id, role="user", content=message_content
            )

            # Запускаем Assistant
            run = self.openai_client.beta.threads.runs.create(
                thread_id=thread_id, assistant_id=self.assistant_id
            )

            # Ожидаем завершения
            while run.status in ["queued", "in_progress", "cancelling"]:
                time.sleep(0.5)
                run = self.openai_client.beta.threads.runs.retrieve(
                    thread_id=thread_id, run_id=run.id
                )

            if run.status == "completed":
                # Получаем ответ
                messages = self.openai_client.beta.threads.messages.list(
                    thread_id=thread_id, order="desc", limit=1
                )

                if messages.data:
                    response_message = messages.data[0]
                    if (
                        response_message.content
                        and response_message.content[0].type == "text"
                    ):
                        ai_response = response_message.content[0].text.value
                        logger.info(
                            f"✅ Ответ AI для {client_id}: {len(ai_response)} символов"
                        )
                        logger.debug(
                            f"Ответ: '{ai_response[:100]}{'...' if len(ai_response) > 100 else ''}'"
                        )

                        # Обновляем время последней обработки
                        self.last_process_time[client_id] = time.time()
                        return ai_response
                else:
                    logger.warning(f"⚠️ Нет сообщений в ответе для {client_id}")

            else:
                print(f"Run завершился со статусом: {run.status}")
                if run.last_error:
                    print(f"Ошибка: {run.last_error}")
                return None

        except Exception as e:
            print(f"Ошибка OpenAI Assistant для клиента {client_id}: {e}")
            return None

        return None

    def get_current_timestamp(self) -> str:
        """Получить текущую временную метку"""
        return datetime.now().isoformat()


# Глобальный экземпляр сервиса
stt_integration_service = STTIntegrationService()
