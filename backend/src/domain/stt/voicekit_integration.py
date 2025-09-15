import os
import grpc
import pyaudio
import numpy as np
import threading
import time
from typing import Callable
from dotenv import load_dotenv

# from tinkoff.cloud.stt.v1 import stt_pb2_grpc, stt_pb2

# from tinkoff_voicekit_client.speech_utils.apis.tinkoff.cloud.stt.v1 import (
#     stt_pb2_grpc,
#     stt_pb2,
# )
from backend.src.domain.logger.logger import get_logger
from backend.src.domain.tinkoff.cloud.stt.v1 import stt_pb2_grpc, stt_pb2

load_dotenv()

logger = get_logger(__name__)


def authorization_metadata(api_key: str, secret_key: str, scope: str):
    """Создает метаданные авторизации для Tinkoff VoiceKit (РАБОЧАЯ версия)"""
    # Получаем фабрику токенов из рабочего кода
    try:
        # Попытка использовать оригинальную фабрику
        from tinkoff.auth import authorization_metadata as tinkoff_auth

        return tinkoff_auth(api_key, secret_key, scope)
    except ImportError:
        logger.warning(
            "⚠️ Не удалось импортировать tinkoff.auth, используем простой формат"
        )
        return (("authorization", f"Bearer {api_key}"),)


class VoiceKitSTTClient:
    """Клиент для интеграции с Tinkoff VoiceKit STT"""

    def __init__(self):
        self.endpoint = os.environ.get("VOICEKIT_ENDPOINT")
        self.api_key = os.environ.get("VOICEKIT_API_KEY")
        self.secret_key = os.environ.get("VOICEKIT_SECRET_KEY")

        if not all([self.endpoint, self.api_key, self.secret_key]):
            logger.warning(
                "⚠️ VoiceKit credentials не настроены. STT работает в тестовом режиме."
            )
            self.is_enabled = False
        else:
            self.is_enabled = True
            logger.info("✅ VoiceKit клиент инициализирован")

        self.active_streams = {}  # client_id -> VoiceKitStream

    def start_stream(
        self, client_id: str, text_callback: Callable[[str, str], None]
    ) -> bool:
        """Запускает STT поток для клиента

        Args:
            client_id: Идентификатор клиента
            text_callback: Функция для обработки распознанного текста (client_id, text)

        Returns:
            bool: True если поток успешно запущен
        """
        if not self.is_enabled:
            logger.warning(
                f"⚠️ VoiceKit не доступен для {client_id}. Используется тестовый режим."
            )

            # В тестовом режиме имитируем получение текста через 5 секунд
            def simulate_text():
                time.sleep(5)
                text_callback(client_id, "Тестовый текст от VoiceKit")
                time.sleep(10)
                text_callback(client_id, "Ещё немного тестового текста для проверки")

            thread = threading.Thread(target=simulate_text, daemon=True)
            thread.start()
            return True

        if client_id in self.active_streams:
            logger.warning(f"⚠️ STT поток для {client_id} уже запущен")
            return False

        try:
            stream = VoiceKitStream(
                client_id=client_id,
                endpoint=self.endpoint,
                api_key=self.api_key,
                secret_key=self.secret_key,
                text_callback=text_callback,
            )

            stream.start()
            self.active_streams[client_id] = stream
            logger.info(f"🎤 STT поток для {client_id} запущен")
            return True

        except Exception as e:
            logger.error(f"❌ Ошибка запуска STT для {client_id}: {e}")
            return False

    def stop_stream(self, client_id: str) -> bool:
        """Остановить STT поток для клиента"""
        if client_id not in self.active_streams:
            logger.warning(f"⚠️ STT поток для {client_id} не найден")
            return False

        try:
            stream = self.active_streams[client_id]
            stream.stop()
            del self.active_streams[client_id]
            logger.info(f"🛑 STT поток для {client_id} остановлен")
            return True

        except Exception as e:
            logger.error(f"❌ Ошибка остановки STT для {client_id}: {e}")
            return False

    def get_active_clients(self) -> list:
        """Получить список активных клиентов"""
        return list(self.active_streams.keys())


class VoiceKitStream:
    """Отдельный STT поток для клиента"""

    def __init__(
        self,
        client_id: str,
        endpoint: str,
        api_key: str,
        secret_key: str,
        text_callback: Callable[[str, str], None],
    ):
        self.client_id = client_id
        self.endpoint = endpoint
        self.api_key = api_key
        self.secret_key = secret_key
        self.text_callback = text_callback

        self.is_running = False
        self.thread = None

    def start(self):
        """Запустить STT поток в отдельном потоке"""
        if self.is_running:
            return

        self.is_running = True
        self.thread = threading.Thread(target=self._run_stt_stream, daemon=True)
        self.thread.start()

    def stop(self):
        """Остановить STT поток"""
        self.is_running = False
        if self.thread:
            self.thread.join(timeout=2.0)

    def _run_stt_stream(self):
        """Основной цикл STT потока"""
        try:
            # Подключение к VoiceKit
            stub = stt_pb2_grpc.SpeechToTextStub(
                grpc.secure_channel(self.endpoint, grpc.ssl_channel_credentials())
            )
            metadata = authorization_metadata(
                self.api_key, self.secret_key, "tinkoff.cloud.stt"
            )

            logger.info(f"🔗 Подключение к VoiceKit для {self.client_id}")

            # В данном случае мы имитируем аудио поток
            # В реальной реализации здесь должен быть реальный аудио поток
            responses = stub.StreamingRecognize(
                self._generate_audio_requests(), metadata=metadata
            )

            # Обработка ответов
            buffer_text = ""
            last_flush_time = time.time()
            response_count = 0

            logger.info(f"🎧 Начинаем слушать аудио для {self.client_id}...")

            for response in responses:
                if not self.is_running:
                    break

                response_count += 1
                if response_count % 10 == 0:
                    logger.debug(f"📊 Получено {response_count} ответов от VoiceKit")

                for result in response.results:
                    for alt in result.recognition_result.alternatives:
                        text_chunk = alt.transcript.strip()
                        if text_chunk:
                            buffer_text += text_chunk + " "
                            logger.info(
                                f"🎯 РАСПОЗНАН ТЕКСТ для {self.client_id}: '{text_chunk}'"
                            )
                        else:
                            logger.debug(f"🔇 Пустой результат от VoiceKit")

                # Отправляем накопленный текст каждые 3 секунды
                if time.time() - last_flush_time >= 3.0:
                    if buffer_text.strip():
                        logger.info(
                            f"📤 Отправка текста для {self.client_id}: {len(buffer_text)} символов"
                        )
                        self.text_callback(self.client_id, buffer_text.strip())
                        buffer_text = ""
                    last_flush_time = time.time()

            # Отправляем оставшийся текст при завершении
            if buffer_text.strip():
                self.text_callback(self.client_id, buffer_text.strip())

        except Exception as e:
            logger.error(f"❌ Ошибка в STT потоке для {self.client_id}: {e}")
        finally:
            logger.info(f"🔚 STT поток для {self.client_id} завершён")

    def _generate_audio_requests(self):
        """Генерация запросов с реальными аудио данными с микрофона"""
        # Первый запрос с конфигурацией
        req = stt_pb2.StreamingRecognizeRequest()
        req.streaming_config.config.encoding = stt_pb2.AudioEncoding.LINEAR16
        req.streaming_config.config.sample_rate_hertz = 16000
        req.streaming_config.config.num_channels = 1
        yield req

        # Настройки аудио
        SAMPLE_RATE = 16000
        CHUNK = 800
        CHANNELS = 2  # микрофон + системный звук

        # Поиск виртуального микрофона
        def find_loopback_device(keyword="PythonSTT"):
            pa = pyaudio.PyAudio()
            for i in range(pa.get_device_count()):
                dev = pa.get_device_info_by_index(i)
                if (
                    keyword.lower() in dev["name"].lower()
                    and dev["maxInputChannels"] > 0
                ):
                    logger.info(
                        f"✅ Найдено аудио устройство: {dev['name']} (index={i})"
                    )
                    return i
            # Если не найдено виртуальное, берем дефолтное
            logger.warning(
                f"⚠️ Устройство '{keyword}' не найдено, используем дефолтный микрофон"
            )
            return None

        device_index = find_loopback_device("PythonSTT")

        # Инициализация аудио потока
        pa = pyaudio.PyAudio()
        try:
            stream = pa.open(
                format=pyaudio.paInt16,
                channels=CHANNELS if device_index else 1,
                rate=SAMPLE_RATE,
                input=True,
                input_device_index=device_index,
                frames_per_buffer=CHUNK,
            )

            logger.info(f"🎤 Аудио поток запущен для {self.client_id}")

            frame_count = 0
            while self.is_running:
                try:
                    time.sleep(0.01)
                    data = np.frombuffer(
                        stream.read(CHUNK, exception_on_overflow=False), dtype=np.int16
                    )

                    if device_index and CHANNELS == 2:
                        # Если виртуальный микрофон с 2 каналами
                        mic_data = data[::2]  # канал 0 = микрофон
                        sys_data = data[1::2]  # канал 1 = системный звук

                        # VU-метр для отладки
                        mic_level = np.abs(mic_data).mean()
                        sys_level = np.abs(sys_data).mean()
                        if (
                            mic_level > 50 or sys_level > 50
                        ):  # Понижаем порог чтобы видеть все
                            bar_mic = "#" * int(mic_level / 300)
                            bar_sys = "-" * int(sys_level / 300)
                            logger.info(
                                f"🎤 Уровень аудио - Mic: {bar_mic:<10} ({mic_level:.0f}) | Sys: {bar_sys:<10} ({sys_level:.0f})"
                            )

                        # Микшируем в моно
                        mixed = (
                            (mic_data.astype(np.int32) + sys_data.astype(np.int32)) // 2
                        ).astype(np.int16)
                        audio_data = mixed
                    else:
                        # Обычный микрофон
                        audio_data = data
                        level = np.abs(audio_data).mean()
                        if level > 100:
                            bar = "#" * int(level / 500)
                            logger.debug(f"🎤 Audio: {bar:<20}")

                    req = stt_pb2.StreamingRecognizeRequest()
                    req.audio_content = audio_data.tobytes()

                    frame_count += 1
                    if frame_count % 100 == 0:
                        logger.info(
                            f"🔊 Отправлено {frame_count} аудио фреймов в VoiceKit"
                        )

                    yield req

                except IOError as e:
                    logger.warning(f"⚠️ Аудио IOError: {e}")
                    continue
                except Exception as e:
                    logger.error(f"❌ Ошибка чтения аудио: {e}")
                    break

        except Exception as e:
            logger.error(f"❌ Ошибка инициализации аудио для {self.client_id}: {e}")
        finally:
            try:
                if "stream" in locals():
                    stream.stop_stream()
                    stream.close()
                pa.terminate()
                logger.info(f"🔇 Аудио поток остановлен для {self.client_id}")
            except Exception as e:
                logger.error(f"❌ Ошибка закрытия аудио: {e}")


# Глобальный экземпляр VoiceKit клиента
voicekit_client = VoiceKitSTTClient()
