from __future__ import annotations

from enum import Enum

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field


app = FastAPI(
    title="Calculator API",
    version="1.0.0",
    description="A small real HTTP API used to demonstrate OpenAPI-backed MCP.",
)


class CalculationInput(BaseModel):
    a: float = Field(description="The first number.")
    b: float = Field(description="The second number.")


class CalculationResult(BaseModel):
    result: float


class OperationName(str, Enum):
    jog = "jog"
    biyog = "biyog"
    customoperation = "customoperation"
    bhag = "bhag"


class Operation(BaseModel):
    name: OperationName
    description: str


class AdminStats(BaseModel):
    request_count: int
    status: str


OPERATIONS = [
    Operation(name=OperationName.jog, description="Add two numbers."),
    Operation(name=OperationName.biyog, description="Subtract b from a."),
    Operation(name=OperationName.customoperation, description="Multiply two numbers."),
    Operation(name=OperationName.bhag, description="Divide a by b."),
]


@app.get("/health", tags=["metadata"], operation_id="get_health")
def get_health() -> dict[str, str]:
    """Return API health status."""
    return {"status": "ok"}


@app.get("/operations", tags=["metadata"], operation_id="list_operations")
def list_operations() -> list[Operation]:
    """List supported calculator operations."""
    return OPERATIONS


@app.post("/add", tags=["calculator"], operation_id="jog")
def add(input: CalculationInput) -> CalculationResult:
    """Add two numbers."""
    return CalculationResult(result=input.a + input.b)


@app.post("/subtract", tags=["calculator"], operation_id="biyog")
def subtract(input: CalculationInput) -> CalculationResult:
    """Subtract b from a."""
    return CalculationResult(result=input.a - input.b)


@app.post("/multiply", tags=["calculator"], operation_id="customoperation")
def multiply(input: CalculationInput) -> CalculationResult:
    """Multiply two numbers."""
    return CalculationResult(result=input.a * input.b)


@app.post("/divide", tags=["calculator"], operation_id="bhag")
def divide(input: CalculationInput) -> CalculationResult:
    """Divide a by b."""
    if input.b == 0:
        raise HTTPException(status_code=400, detail="Cannot divide by zero.")
    return CalculationResult(result=input.a / input.b)


@app.get("/admin/stats", tags=["admin"], operation_id="get_admin_stats")
def get_admin_stats() -> AdminStats:
    """Return internal admin statistics."""
    return AdminStats(request_count=42, status="internal")
