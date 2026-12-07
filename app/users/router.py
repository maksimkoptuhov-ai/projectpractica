from fastapi import APIRouter

from app.auth.dependencies import CurrentUser, Db
from . import service
from .schemas import RegisterUser, RenameUser, UserResponse

router = APIRouter(prefix="/users", tags=["Пользователи"])


@router.post("/register", status_code=201, response_model=UserResponse)
def register(data: RegisterUser, db: Db):
    return service.register(db, data)


@router.get("/me", response_model=UserResponse)
def profile(user: CurrentUser):
    return user


@router.patch("/me", response_model=UserResponse)
def rename(data: RenameUser, user: CurrentUser, db: Db):
    user.username = data.username
    return service.save_user(db, user)
