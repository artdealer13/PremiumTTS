from typing import Any, Dict, List

from pydantic import BaseModel, Field


class SynthesizeSegment(BaseModel):
    language: str | None = None
    text: str | None = None
    start: float | None = None
    end: float | None = None


class SynthesizeV2Response(BaseModel):
    status: str = Field(default="success")
    file_url: str
    file_name: str
    output_type: str
    partial: bool = False
    partial_message: str = ""
    segments: List[Dict[str, Any]] = Field(default_factory=list)
    alignment_map: List[Dict[str, Any]] = Field(default_factory=list)
    processing_time_ms: int
    warnings: List[Dict[str, Any]] = Field(default_factory=list)
    ssml_enabled: bool = False
    ssml_auto: bool = False
    request_id: str
    provider_used: str
    degradation_reason: str = ""
    degradation_message: str = ""
