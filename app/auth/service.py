import hashlib
import secrets
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import utc_now
from app.users.models import User
from app.users.service import passwords
from .models import AuthSession
from .schemas import Login

SESSION_SECONDS = 86400


def unauthorized(message="Требуется действующая сессия"):
    return HTTPException(401, message, headers={"WWW-Authenticate": "Bearer"})


def token_hash(token: str):
    return hashlib.sha256(token.encode()).hexdigest()


def login(db: Session, data: Login):
    user = db.scalar(select(User).where(User.username == data.username))
    if user is None or not passwords.verify(data.password, user.password_hash):
        raise unauthorized("Неверное имя или пароль")
    token = secrets.token_urlsafe(32)
    now = utc_now()
    db.add(AuthSession(user_id=user.id, token_hash=token_hash(token),
                       created_at=now, expires_at=now + timedelta(seconds=SESSION_SECONDS)))
    db.commit()
    return token


def find_session(db: Session, token: str):
    session = db.scalar(select(AuthSession).where(
        AuthSession.token_hash == token_hash(token), AuthSession.expires_at > utc_now()
    ))
    if session is None:
        raise unauthorized()
    return session


def logout(db: Session, session: AuthSession):
    db.delete(session)
    db.commit()
