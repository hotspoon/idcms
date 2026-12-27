from uuid import UUID, uuid4

from fastapi.responses import JSONResponse
from pydantic import BaseModel


class Problem(BaseModel):
    type: str
    title: str
    status: int
    detail: str
    code: str
    trace_id: str


def problem(
    status: int, code: str, title: str, detail: str, trace_id: UUID | None = None
) -> JSONResponse:
    payload = Problem(
        type=f"urn:idcms:problem:{code.lower().replace('_', '-')}",
        title=title,
        status=status,
        detail=detail,
        code=code,
        trace_id=str(trace_id or uuid4()),
    )
    return JSONResponse(
        status_code=status,
        content=payload.model_dump(),
        headers={"Cache-Control": "no-store"},
        media_type="application/problem+json",
    )


def problem_response(description: str) -> dict:
    return {
        "description": description,
        "content": {"application/problem+json": {"schema": Problem.model_json_schema()}},
    }
