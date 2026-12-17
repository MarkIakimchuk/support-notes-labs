from typing import Annotated

from fastapi import HTTPException, Path, Query
from pydantic import AwareDatetime
from sqlalchemy import select

from app.auth import CurrentUser
from app.database import Database
from app.http import ApiRouter
from app.models import Post, User
from app.repository import Repository
from app.schemas import PostInput, PostView

router = ApiRouter(prefix="/posts", tags=["Посты"])
PostId = Annotated[int, Path(gt=0, description="Номер поста")]


@router.get("", response_model=list[PostView], summary="Список постов")
def list_posts(db: Database):
    return Repository(db, Post).list()


@router.get("/by-author/{user_id}", response_model=list[PostView], summary="Найти посты автора")
def posts_by_author(
    user_id: Annotated[int, Path(gt=0)],
    db: Database,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    created_from: Annotated[AwareDatetime | None, Query(description="Начало периода, включительно")] = None,
    created_to: Annotated[AwareDatetime | None, Query(description="Конец периода, исключительно")] = None,
) -> list[Post]:
    if created_from is not None and created_to is not None and created_from >= created_to:
        raise HTTPException(422, "Дата начала должна быть раньше даты окончания")
    Repository(db, User).require(user_id)
    statement = select(Post).where(Post.user_id == user_id)
    if created_from is not None:
        statement = statement.where(Post.created_at >= created_from)
    if created_to is not None:
        statement = statement.where(Post.created_at < created_to)
    return list(db.scalars(
        statement.order_by(Post.created_at.desc().nulls_last(), Post.id.desc()).offset(offset).limit(limit)
    ))


@router.get("/{post_id}", response_model=PostView, summary="Один пост")
def read_post(post_id: PostId, db: Database):
    return Repository(db, Post).require(post_id)


@router.post("", status_code=201, response_model=PostView, summary="Создать пост")
def create_post(data: PostInput, db: Database, current_id: CurrentUser):
    with db.begin():
        return Repository(db, Post).create({**data.model_dump(), "user_id": current_id})


@router.put("/{post_id}", response_model=PostView, summary="Заменить пост")
def update_post(post_id: PostId, data: PostInput, db: Database, current_id: CurrentUser):
    repository = Repository(db, Post)
    with db.begin():
        repository.require(post_id, lock=True)
        return repository.upsert(post_id, data.model_dump())


@router.delete("/{post_id}", status_code=204, summary="Удалить пост")
def delete_post(post_id: PostId, db: Database, current_id: CurrentUser):
    with db.begin():
        db.delete(Repository(db, Post).require(post_id, lock=True))
