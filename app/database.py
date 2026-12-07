from datetime import datetime, timezone
from typing import Annotated

from pydantic import PlainSerializer
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session

engine = create_engine("sqlite:///taskbox.db")


@event.listens_for(engine, "connect")
def enable_foreign_keys(connection, _):
    connection.execute("PRAGMA foreign_keys=ON")


class Base(DeclarativeBase):
    pass


def utc_now():
    # SQLite хранит время без часового пояса. В базе всегда используем UTC.
    return datetime.now(timezone.utc).replace(tzinfo=None)


UtcTime = Annotated[datetime, PlainSerializer(lambda dt: dt.isoformat() + "Z", return_type=str, when_used="json")]


def get_db():
    with Session(engine) as db:
        yield db
