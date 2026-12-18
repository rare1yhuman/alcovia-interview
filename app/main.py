from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.errors import ToolError, describe_validation, error_body
from app.permissions import resolve_caller
from app.registry import ALL_TOOLS, TOOLS
from app.repository import Repository, load_source_data
from app.schemas import ToolRequest


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.repo = Repository(load_source_data())
    yield


app = FastAPI(title="Alcovia Tools", lifespan=lifespan)


# Refusals use HTTP 200: the caller reads "ok" in the body, as the brief shows.
@app.exception_handler(ToolError)
async def handle_tool_error(request: Request, exc: ToolError) -> JSONResponse:
    return JSONResponse(error_body(exc.code, exc.message))


@app.exception_handler(RequestValidationError)
async def handle_bad_request(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    return JSONResponse(
        error_body("invalid_request", describe_validation(exc.errors()))
    )


@app.get("/tools")
def list_tools() -> list[dict[str, Any]]:
    return [tool.describe() for tool in ALL_TOOLS]


@app.post("/tools/{tool_name}")
def call_tool(tool_name: str, body: ToolRequest, request: Request) -> dict[str, Any]:
    tool = TOOLS.get(tool_name)
    if tool is None:
        raise ToolError("not_found", "There is no tool with this name.")

    repo: Repository = request.app.state.repo
    with repo.lock:
        caller = resolve_caller(repo, body.caller_id, body.role)
        try:
            args = tool.args_model.model_validate(body.args)
        except ValidationError as exc:
            message = describe_validation(exc.errors())
            raise ToolError("invalid_request", message) from None
        result = tool.handler(repo, caller, args)

    return {"ok": True, "data": result.model_dump(mode="json")}


@app.post("/reset")
def reset(request: Request) -> dict[str, Any]:
    repo: Repository = request.app.state.repo
    with repo.lock:
        repo.reset()
    return {"ok": True, "data": {}}
