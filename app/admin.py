from typing import Annotated

from fastapi import Body, Depends, FastAPI, HTTPException

from app.auth import CurrentUser
from app.database import settings
from app.http import ApiRouter, configure_http, logger
from app.schemas import AdminUserWrite, UserView
from app.users import UserId, Users


def require_admin(user_id: CurrentUser) -> int:
    if user_id not in settings.admin_user_ids:
        raise HTTPException(403, "Требуются права администратора")
    return user_id


Admin = Annotated[int, Depends(require_admin)]
router = ApiRouter(prefix="/users", tags=["Управление пользователями"])


@router.get("", response_model=list[UserView])
def users_list(controller: Users, admin: Admin):
    return controller.repository.list()


@router.get("/{user_id}", response_model=UserView)
def user_details(user_id: UserId, controller: Users, admin: Admin):
    return controller.repository.require(user_id)


@router.put("", response_model=UserView)
def user_upsert(data: AdminUserWrite, controller: Users, admin: Admin):
    return controller.upsert_many([data])[0]


@router.put("/batch", response_model=list[UserView])
def users_upsert(
    entries: Annotated[list[AdminUserWrite], Body(min_length=1, max_length=50)],
    controller: Users,
    admin: Admin,
):
    return controller.upsert_many(entries)


@router.delete("/{user_id}", status_code=204)
def user_delete(user_id: UserId, controller: Users, admin: Admin):
    controller.delete(user_id)
    logger.info("admin=%s deleted user=%s", admin, user_id)


def create_admin_app() -> FastAPI:
    app = FastAPI(title="База решений — управление пользователями", version="5.0")
    configure_http(app, "admin")
    app.include_router(router)
    return app
