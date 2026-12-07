from pydantic import BaseModel, ConfigDict

from app.users.schemas import Password, Username


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: Username
    password: Password


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
