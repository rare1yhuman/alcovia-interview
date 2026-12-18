from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.repository import Repository, load_source_data


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.repo = Repository(load_source_data())
    yield


app = FastAPI(title="Alcovia Tools", lifespan=lifespan)
