from typing import Annotated

import bcrypt
from fastapi import Depends, HTTPException, Path
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import CurrentUser
from app.database import Database
from app.http import ApiRouter
from app.models import User
from app.repository import Repository
from app.schemas import AdminUserWrite, Registration, UserInput, UserView

router = ApiRouter(prefix="/users", tags=["Пользователи"])
UserId = Annotated[int, Path(gt=0)]


class UserController:
    def __init__(self, db: Session):
        self.db = db
        self.repository = Repository(db, User)

    def _create(self, data: Registration) -> User:
        return self.repository.create({
            "username": data.username,
            "display_name": data.display_name,
            "password_hash": bcrypt.hashpw(data.password.encode(), bcrypt.gensalt()).decode(),
            "email": data.email,
        })

    def _update(self, key: int, data: UserInput) -> User:
        self.repository.require(key, lock=True)
        return self.repository.upsert(key, data.model_dump())

    def create(self, data: Registration) -> User:
        try:
            with self.db.begin():
                return self._create(data)
        except IntegrityError as error:
            raise HTTPException(409, "Имя пользователя занято") from error

    def update(self, key: int, data: UserInput) -> User:
        try:
            with self.db.begin():
                return self._update(key, data)
        except IntegrityError as error:
            raise HTTPException(409, "Имя пользователя занято") from error

    def upsert_many(self, entries: list[AdminUserWrite]) -> list[User]:
        results = []
        try:
            with self.db.begin():
                for entry in entries:
                    profile = UserInput(username=entry.username, display_name=entry.display_name)
                    if entry.id is None and entry.password is not None:
                        results.append(self._create(Registration(
                            username=profile.username, display_name=profile.display_name, password=entry.password,
                        )))
                    elif entry.id is not None:
                        results.append(self._update(entry.id, profile))
        except IntegrityError as error:
            raise HTTPException(409, "Имя пользователя занято") from error
        return results

    def delete(self, key: int):
        with self.db.begin():
            self.db.delete(self.repository.require(key, lock=True))


def get_user_controller(db: Database) -> UserController:
    return UserController(db)


Users = Annotated[UserController, Depends(get_user_controller)]


@router.get("", response_model=list[UserView])
def list_users(controller: Users):
    return controller.repository.list()


@router.get("/{user_id}", response_model=UserView)
def read_user(user_id: UserId, controller: Users):
    return controller.repository.require(user_id)


@router.post("", status_code=201, response_model=UserView)
def create_user(data: Registration, controller: Users):
    return controller.create(data)


@router.put("/{user_id}", response_model=UserView)
def update_user(user_id: UserId, data: UserInput, controller: Users, current_id: CurrentUser):
    if user_id != current_id:
        raise HTTPException(403, "Можно менять только свой профиль")
    return controller.update(user_id, data)


@router.delete("/{user_id}", status_code=204)
def delete_user(user_id: UserId, controller: Users, current_id: CurrentUser):
    if user_id != current_id:
        raise HTTPException(403, "Можно удалить только свой профиль")
    controller.delete(user_id)
