from fastapi import HTTPException
from pwdlib import PasswordHash
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .models import User
from .schemas import RegisterUser

passwords = PasswordHash.recommended()


def save_user(db: Session, user: User):
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Имя уже занято")
    return user


def register(db: Session, data: RegisterUser):
    user = User(username=data.username, password_hash=passwords.hash(data.password))
    return save_user(db, user)
