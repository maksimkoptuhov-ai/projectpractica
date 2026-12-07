from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import utc_now
from .models import Task
from .schemas import CreateTask, UpdateTask


def create(db: Session, owner: int, data: CreateTask):
    now = utc_now()
    task = Task(**data.model_dump(), user_id=owner, created_at=now, updated_at=now)
    db.add(task)
    db.commit()
    return task


def find(db: Session, owner: int, task_id: int):
    task = db.scalar(select(Task).where(Task.id == task_id, Task.user_id == owner))
    if task is None:
        raise HTTPException(404, "Задача не найдена")
    return task


def list_tasks(db: Session, owner: int, status, priority, search, limit: int, offset: int, due_date=None):
    matching = select(Task).where(Task.user_id == owner)
    for column, value in ((Task.status, status), (Task.priority, priority), (Task.due_date, due_date)):
        if value is not None:
            matching = matching.where(column == value)
    if search:
        matching = matching.where(Task.title.contains(search, autoescape=True))

    count_query = select(func.count()).select_from(matching.subquery())
    page_query = matching.order_by(Task.id.desc()).offset(offset).limit(limit)
    return {
        "items": list(db.scalars(page_query)),
        "total": db.scalar(count_query),
        "limit": limit,
        "offset": offset,
    }


def update(db: Session, task: Task, data: UpdateTask):
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(task, field, value)
    task.updated_at = utc_now()
    db.commit()
    return task


def delete(db: Session, task: Task):
    db.delete(task)
    db.commit()
