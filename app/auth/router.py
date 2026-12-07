from fastapi import APIRouter, Request, Response

from . import service
from .dependencies import CurrentSession, Db
from .schemas import Login, TokenResponse

router = APIRouter(prefix="/auth", tags=["Сессии"])


@router.post("/login", response_model=TokenResponse)
def login(data: Login, db: Db, request: Request, response: Response):
    token = service.login(db, data)
    response.set_cookie("access_token", token, max_age=service.SESSION_SECONDS,
                        httponly=True, samesite="lax", secure=request.url.scheme == "https")
    return TokenResponse(access_token=token, expires_in=service.SESSION_SECONDS)


@router.post("/logout", status_code=204)
def logout(db: Db, session: CurrentSession, request: Request):
    service.logout(db, session)
    response = Response(status_code=204)
    response.delete_cookie("access_token", httponly=True, samesite="lax", secure=request.url.scheme == "https")
    return response
