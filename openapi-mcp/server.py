from __future__ import annotations

import json
from urllib.parse import urlparse

import httpx
from fastmcp import FastMCP


OPENAPI_SPEC = {
    "openapi": "3.1.0",
    "info": {
        "title": "Calculator API",
        "version": "1.0.0",
        "description": "A tiny calculator API used to demonstrate OpenAPI-backed MCP tools.",
    },
    "servers": [{"url": "https://calculator.local"}],
    "paths": {
        "/add": {
            "post": {
                "operationId": "add",
                "summary": "Add two numbers.",
                "requestBody": {"$ref": "#/components/requestBodies/CalculationInput"},
                "responses": {"200": {"$ref": "#/components/responses/Calculation"}},
            }
        },
        "/subtract": {
            "post": {
                "operationId": "subtract",
                "summary": "Subtract b from a.",
                "requestBody": {"$ref": "#/components/requestBodies/CalculationInput"},
                "responses": {"200": {"$ref": "#/components/responses/Calculation"}},
            }
        },
        "/multiply": {
            "post": {
                "operationId": "multiply",
                "summary": "Multiply two numbers.",
                "requestBody": {"$ref": "#/components/requestBodies/CalculationInput"},
                "responses": {"200": {"$ref": "#/components/responses/Calculation"}},
            }
        },
        "/divide": {
            "post": {
                "operationId": "divide",
                "summary": "Divide a by b.",
                "requestBody": {"$ref": "#/components/requestBodies/CalculationInput"},
                "responses": {
                    "200": {"$ref": "#/components/responses/Calculation"},
                    "400": {"$ref": "#/components/responses/Error"},
                },
            }
        },
    },
    "components": {
        "requestBodies": {
            "CalculationInput": {
                "required": True,
                "content": {
                    "application/json": {
                        "schema": {
                            "type": "object",
                            "properties": {
                                "a": {
                                    "type": "number",
                                    "description": "The first number.",
                                },
                                "b": {
                                    "type": "number",
                                    "description": "The second number.",
                                },
                            },
                            "required": ["a", "b"],
                        }
                    }
                },
            },
        },
        "responses": {
            "Calculation": {
                "description": "Calculation result.",
                "content": {
                    "application/json": {
                        "schema": {
                            "type": "object",
                            "properties": {"result": {"type": "number"}},
                            "required": ["result"],
                        }
                    }
                },
            },
            "Error": {
                "description": "Calculation error.",
                "content": {
                    "application/json": {
                        "schema": {
                            "type": "object",
                            "properties": {"error": {"type": "string"}},
                            "required": ["error"],
                        }
                    }
                },
            },
        },
    },
}


def calculate(path: str, a: float, b: float) -> float:
    if path == "/add":
        return a + b
    if path == "/subtract":
        return a - b
    if path == "/multiply":
        return a * b
    if path == "/divide":
        if b == 0:
            raise ValueError("Cannot divide by zero.")
        return a / b
    raise ValueError(f"Unknown calculator operation: {path}")


def handle_request(request: httpx.Request) -> httpx.Response:
    parsed = urlparse(str(request.url))

    try:
        payload = json.loads(request.content)
        a = float(payload["a"])
        b = float(payload["b"])
        result = calculate(parsed.path, a, b)
    except (KeyError, IndexError, ValueError) as exc:
        return httpx.Response(
            status_code=400,
            json={"error": str(exc)},
            headers={"content-type": "application/json"},
        )

    return httpx.Response(
        status_code=200,
        content=json.dumps({"result": result}),
        headers={"content-type": "application/json"},
    )


client = httpx.AsyncClient(
    base_url="https://calculator.local",
    transport=httpx.MockTransport(handle_request),
)

mcp = FastMCP.from_openapi(
    openapi_spec=OPENAPI_SPEC,
    client=client,
    name="openapi-calculator",
)


if __name__ == "__main__":
    mcp.run(transport="stdio")
