from dataclasses import asdict

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from ..compiler.diagnostics import CompilerError, Diagnostic
from ..compiler.pipeline import Representation, TacMode, compile_source
from ..representations.result import Result


router = APIRouter(prefix="/api", tags=["Compiler"])


class AnalysisRequest(BaseModel):
    source: str
    representation: Representation
    tac_mode: TacMode = "lecture"


class AnalysisResponse(BaseModel):
    result: Result | None = None
    diagnostics: list[Diagnostic] = Field(default_factory=list)


@router.get("/health")
def health():
    return {"status": "ok"}


@router.post("/generate", response_model=AnalysisResponse)
def generate(request: AnalysisRequest):
    try:
        return AnalysisResponse(result=compile_source(request.source, request.representation, request.tac_mode))
    except CompilerError as error:
        return JSONResponse(status_code=422, content={"result": None, "diagnostics": [asdict(error.diagnostic)]})
