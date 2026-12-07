from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import APIKeyCookie, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.users.models import User
from .models import AuthSession
from .service import find_session, unauthorized

Db = Annotated[Session, Depends(get_db)]
bearer = HTTPBearer(auto_error=False)
cookie = APIKeyCookie(name="access_token", auto_error=False)


def get_session(request: Request, db: Db,
                header: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
                cookie_token: Annotated[str | None, Depends(cookie)]):
    if "authorization" in request.headers:
        if header is None:
            raise unauthorized()
        token = header.credentials
    else:
        token = cookie_token
    if not token:
        raise unauthorized()
    return find_session(db, token)


CurrentSession = Annotated[AuthSession, Depends(get_session)]


def get_user(db: Db, session: CurrentSession):
    return db.get(User, session.user_id)


CurrentUser = Annotated[User, Depends(get_user)]
