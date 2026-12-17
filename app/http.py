import logging
from dataclasses import dataclass
from uuid import uuid4

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.types import ASGIApp

logger = logging.getLogger("uvicorn.error")


@dataclass(frozen=True)
class RequestSession:
    request_id: str
    application: str


class SessionMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp, application: str):
        super().__init__(app)
        self.application = application

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        session = RequestSession(str(uuid4()), self.application)
        request.state.session = session
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("request=%s area=%s unexpected error", session.request_id, session.application)
            raise
        response.headers.setdefault("X-Request-ID", session.request_id)
        if response.status_code >= 400:
            logger.warning(
                "request=%s area=%s method=%s status=%s",
                response.headers["X-Request-ID"], session.application, request.method, response.status_code,
            )
        return response


class ApiRouter(APIRouter):
    def __init__(self, **options):
        responses = {
            422: {"description": "Ошибка валидации запроса"},
            **options.pop("responses", {}),
        }
        super().__init__(responses=responses, **options)


def configure_http(app: FastAPI, area: str) -> None:
    app.add_middleware(SessionMiddleware, application=area)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "message": "Проверьте поля и параметры запроса",
                "request_id": request.state.session.request_id,
                "detail": [
                    {"loc": error["loc"], "msg": error["msg"], "type": error["type"]}
                    for error in exc.errors()
                ],
            },
        )
