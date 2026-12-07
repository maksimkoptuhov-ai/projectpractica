import re
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, StringConstraints, model_validator

from app.database import UtcTime

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Description = Annotated[str, StringConstraints(max_length=2000)]
Status = Literal["pending", "in_progress", "completed"]
Priority = Literal["low", "medium", "high"]


def check_date(value):
    if not isinstance(value, date) and not (isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value)):
        raise ValueError("Укажите дату в формате YYYY-MM-DD")
    return value


DueDate = Annotated[date, BeforeValidator(check_date)]


class CreateTask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Title
    description: Description | None = None
    status: Status = "pending"
    priority: Priority = "medium"
    due_date: DueDate | None = None


class UpdateTask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Title | None = None
    description: Description | None = None
    status: Status | None = None
    priority: Priority | None = None
    due_date: DueDate | None = None

    @model_validator(mode="after")
    def check_changes(self):
        if not self.model_fields_set:
            raise ValueError("Передайте хотя бы одно поле")
        for field in self.model_fields_set & {"title", "status", "priority"}:
            if getattr(self, field) is None:
                raise ValueError(f"Поле {field} не может быть null")
        return self


class TaskResponse(CreateTask):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    created_at: UtcTime
    updated_at: UtcTime


class TaskPage(BaseModel):
    items: list[TaskResponse]
    total: int
    limit: int
    offset: int
