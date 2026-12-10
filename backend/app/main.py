"""HTTP entry point. Run with `uvicorn app.main:app`."""

from typing import Literal

from fastapi import APIRouter, FastAPI
from pydantic import BaseModel

router = APIRouter()


class Health(BaseModel):
    status: Literal["ok"]


@router.get("/healthz")
async def healthz() -> Health:
    return Health(status="ok")


def create_app() -> FastAPI:
    app = FastAPI(title="Logistics Ops Automation")
    app.include_router(router)
    return app


app = create_app()
