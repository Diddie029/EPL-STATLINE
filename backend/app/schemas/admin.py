from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class AdminAuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_user_id: int | None
    actor_role: str
    action: str
    resource_type: str
    resource_id: str | None
    old_values: dict[str, Any] | None
    new_values: dict[str, Any] | None
    reason: str | None
    request_id: str
    ip_address: str | None
    outcome: str
    created_at: datetime


class AdminAuditLogPageResponse(BaseModel):
    items: list[AdminAuditLogResponse]
    total: int
    page: int
    page_size: int


class PlatformSettingUpdate(BaseModel):
    registration_enabled: bool | None = None
    maintenance_mode: bool | None = None
    sync_interval_minutes: int | None = Field(default=None, ge=15, le=1440)
    sync_scheduler_enabled: bool | None = None


class FeatureFlagUpdate(BaseModel):
    enabled: bool


class SchedulerUpdate(BaseModel):
    enabled: bool | None = None
    interval_minutes: int | None = Field(default=None, ge=15, le=1440)


class DataRecordUpdate(BaseModel):
    values: dict[str, Any]
    reason: str | None = Field(default=None, max_length=4000)


class IncidentUpdate(BaseModel):
    status: str = Field(pattern=r"^(OPEN|ACKNOWLEDGED|RESOLVED)$")
    assigned_to_user_id: int | None = Field(default=None, ge=1)
    resolution_notes: str | None = Field(default=None, max_length=4000)


class IncidentCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=3, max_length=4000)
    severity: str = Field(pattern=r"^(INFO|WARNING|ERROR|CRITICAL)$")
    source: str = Field(min_length=2, max_length=80)


class AdminNotificationCreate(BaseModel):
    recipient_user_id: int | None = Field(default=None, ge=1)
    title: str = Field(min_length=3, max_length=200)
    body: str = Field(min_length=3, max_length=4000)
    severity: str = Field(default="INFO", pattern=r"^(INFO|WARNING|ERROR|CRITICAL)$")
    link: str | None = Field(default=None, max_length=500)


class UsageEventCreate(BaseModel):
    section: str = Field(pattern=r"^(overview|fixtures|standings|statistics|clubs|players|fpl|fpl_optimizer|fpl_scout|admin)$")
    event_type: str = Field(default="page_view", pattern=r"^page_view$")
