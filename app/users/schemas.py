from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.database import UtcTime


Username = Annotated[str, StringConstraints(min_length=3, max_length=32, pattern=r"^[a-z0-9_]+$")]
Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]


class RenameUser(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: Username


class RegisterUser(RenameUser):
    password: Password


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    created_at: UtcTime
