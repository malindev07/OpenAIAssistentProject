from enum import Enum

from pydantic import BaseModel, Field


class WebSocketTypes(Enum):
    PING = "ping"
    STT_REGISTER = "stt_register"
    STT_START = "stt_start"
    PROCESS_REQUEST = "process_request"
    IMMEDIATE_REQUEST = "immediate_request"


class WebsocketMessage(BaseModel):
    type: str
    client_id: str
    timestamp: str


class PingTypeResponse(BaseModel):
    type: str = Field(default="pong")
    timestamp: str


class STTRegisterTypeResponse(BaseModel):
    type: str = Field(default="registration_success")
    status: str = Field(default="ok")
    registration: str = Field(default="successful")
    client_id: str


class STTStartResponse(BaseModel):
    type: str = Field(default="call_started")
    status: str = Field(default="ok")
    client_id: str


class UnknownTypeResponse(BaseModel):
    error: str = Field(default="error")
    error_msg: str = Field(default="Invalid type")


class NotTypeResponse(BaseModel):
    error: str = Field(default="error")
    error_msg: str = Field(default="Invalid data, not type in json")


class ErrorDataResponse(BaseModel):
    error: str = Field(default="error")
    error_msg: str = Field(default="Invalid data")


class ProcessRequestResponse(BaseModel):
    type: str = Field(default="ai_response")
    content: str
    timestamp: str
    interval_index: int = Field(default=0)


class ImmediateRequestResponse(BaseModel):
    type: str = Field(default="ai_response")
    content: str
    timestamp: str
    urgent: bool = Field(default=True)


class AIErrorResponse(BaseModel):
    type: str = Field(default="error")
    error_message: str
    timestamp: str


class WebsocketResponse(BaseModel):
    data: dict[str, str | int | bool]
