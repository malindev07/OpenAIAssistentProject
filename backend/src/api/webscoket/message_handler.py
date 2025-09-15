from dataclasses import dataclass

from backend.src.api.webscoket.models import (
    WebSocketTypes,
    WebsocketMessage,
    NotTypeResponse,
    UnknownTypeResponse,
    STTStartResponse,
    STTRegisterTypeResponse,
    PingTypeResponse,
    ProcessRequestResponse,
    ImmediateRequestResponse,
    AIErrorResponse,
    WebsocketResponse,
)
from backend.src.domain.stt.stt_integration_service import stt_integration_service
from backend.src.domain.stt.voicekit_integration import voicekit_client


@dataclass
class MessageHandler:
    """Обработчик сообщений"""

    TYPES = [
        "ping",
        "stt_register",
        "stt_start",
        "process_request",
        "immediate_request",
    ]

    async def get_response_by_type(
        self, msg_data: WebsocketMessage
    ) -> WebsocketResponse:

        if msg_data.type not in self.TYPES:
            res = await self._invalid_data()
            return WebsocketResponse(data=res.model_dump())

        if msg_data.type == WebSocketTypes.PING.value:
            res = await self._ping(msg_data)
        elif msg_data.type == WebSocketTypes.STT_REGISTER.value:
            res = await self._stt_register(msg_data.client_id)
        elif msg_data.type == WebSocketTypes.STT_START.value:
            res = await self._stt_start(msg_data.client_id)
        elif msg_data.type == WebSocketTypes.PROCESS_REQUEST.value:
            res = await self._process_request(msg_data.client_id)
        elif msg_data.type == WebSocketTypes.IMMEDIATE_REQUEST.value:
            res = await self._immediate_request(msg_data.client_id)
        else:
            res = await self._unknown_type()

        return WebsocketResponse(data=res.model_dump())

    async def _ping(self, msg_data: WebsocketMessage) -> PingTypeResponse:
        return PingTypeResponse(timestamp=msg_data.timestamp)

    async def _stt_register(self, client_id: str) -> STTRegisterTypeResponse:
        return STTRegisterTypeResponse(client_id=client_id)

    async def _stt_start(self, client_id: str) -> STTStartResponse:
        # Запускаем STT сессию для клиента
        stt_integration_service.start_session(client_id)

        # Запускаем VoiceKit поток с callback для добавления текста в буфер
        def on_text_received(client_id: str, text: str):
            """Callback для получения текста от VoiceKit"""
            stt_integration_service.add_transcription(client_id, text)

        # Запускаем VoiceKit STT поток
        voicekit_client.start_stream(client_id, on_text_received)

        return STTStartResponse(client_id=client_id)

    async def _process_request(
        self, client_id: str
    ) -> ProcessRequestResponse | AIErrorResponse:
        """Обработка запроса по интервалу"""
        try:
            ai_response = await stt_integration_service.process_with_openai(
                client_id, urgent=False
            )

            if ai_response:
                return ProcessRequestResponse(
                    content=ai_response,
                    timestamp=stt_integration_service.get_current_timestamp(),
                )
            else:
                return AIErrorResponse(
                    error_message="Нет данных для обработки или ошибка OpenAI",
                    timestamp=stt_integration_service.get_current_timestamp(),
                )
        except Exception as e:
            return AIErrorResponse(
                error_message=f"Ошибка обработки запроса: {str(e)}",
                timestamp=stt_integration_service.get_current_timestamp(),
            )

    async def _immediate_request(
        self, client_id: str
    ) -> ImmediateRequestResponse | AIErrorResponse:
        """Обработка немедленного запроса"""
        try:
            ai_response = await stt_integration_service.process_with_openai(
                client_id, urgent=True
            )

            if ai_response:
                return ImmediateRequestResponse(
                    content=ai_response,
                    timestamp=stt_integration_service.get_current_timestamp(),
                )
            else:
                return AIErrorResponse(
                    error_message="Нет данных для обработки или ошибка OpenAI",
                    timestamp=stt_integration_service.get_current_timestamp(),
                )
        except Exception as e:
            return AIErrorResponse(
                error_message=f"Ошибка обработки немедленного запроса: {str(e)}",
                timestamp=stt_integration_service.get_current_timestamp(),
            )

    async def _unknown_type(self) -> UnknownTypeResponse:
        return UnknownTypeResponse()

    async def _invalid_data(self) -> NotTypeResponse:
        return NotTypeResponse()

    def stop_stt_for_client(self, client_id: str) -> bool:
        """Остановить STT сессию для клиента"""
        # Остановка VoiceKit потока
        voicekit_success = voicekit_client.stop_stream(client_id)

        # Остановка сессии в integration service
        stt_integration_service.stop_session(client_id)

        return voicekit_success


message_handler = MessageHandler()
