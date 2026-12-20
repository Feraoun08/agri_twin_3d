from __future__ import annotations

from pydantic import BaseModel, Field


class SpeedRequest(BaseModel):
    speed_multiplier: float = Field(gt=0, allow_inf_nan=False)


class ActuatorCommandRequest(BaseModel):
    target_value: float = Field(allow_inf_nan=False)


class MessageResponse(BaseModel):
    message: str
