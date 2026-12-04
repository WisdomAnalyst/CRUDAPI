from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class ClassifyInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=2000)

class ClassifyOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    category: Literal["billing", "bug", "feature", "other"]
    urgency: Literal["low", "normal", "high"]
    confidence: float = Field(ge=0, le=1)
    reason: str = Field(min_length=1, max_length=300)