from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response

from app.auth.dependencies import CurrentUser, Db
from . import service
from .models import Task
from .schemas import CreateTask, DueDate, Priority, Status, TaskPage, TaskResponse, Title, UpdateTask

router = APIRouter(prefix="/tasks", tags=["Задачи"])


def own_task(task_id: Annotated[int, Path(gt=0)], user: CurrentUser, db: Db):
    return service.find(db, user.id, task_id)


OwnTask = Annotated[Task, Depends(own_task)]


@router.post("", status_code=201, response_model=TaskResponse)
def create(data: CreateTask, user: CurrentUser, db: Db):
    return service.create(db, user.id, data)


@router.get("", response_model=TaskPage)
def list_tasks(user: CurrentUser, db: Db, status: Status | None = None,
               priority: Priority | None = None, search: Title | None = None,
               limit: Annotated[int, Query(ge=1, le=100)] = 20,
               offset: Annotated[int, Query(ge=0)] = 0, due_date: DueDate | None = None):
    return service.list_tasks(db, user.id, status, priority, search, limit, offset, due_date)


@router.get("/{task_id}", response_model=TaskResponse)
def get(task: OwnTask):
    return task


@router.patch("/{task_id}", response_model=TaskResponse)
def update(data: UpdateTask, task: OwnTask, db: Db):
    return service.update(db, task, data)


@router.delete("/{task_id}", status_code=204)
def delete(task: OwnTask, db: Db):
    service.delete(db, task)
    return Response(status_code=204)
