from __future__ import annotations

import argparse
import copy
import json
import os
import sys
from pathlib import Path
from typing import Any

import httpx
from fastmcp import FastMCP
from fastmcp.server.providers.openapi import MCPType, RouteMap


DEFAULT_API_BASE_URL = "http://127.0.0.1:8000"
DEFAULT_API_SPEC_URL = f"{DEFAULT_API_BASE_URL}/openapi.json"


def getenv(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name)
    if value is None or value == "":
        return default
    return value


def parse_bool(value: str | bool | None, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return value.lower() in {"1", "true", "yes", "on"}


def parse_csv(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Create an MCP server from an OpenAPI specification."
    )
    parser.add_argument("--api-name", default=getenv("API_NAME", "openapi-calculator"))
    parser.add_argument(
        "--api-url",
        "--api-base-url",
        dest="api_base_url",
        default=getenv("API_BASE_URL", getenv("CALCULATOR_API_BASE_URL", DEFAULT_API_BASE_URL)),
        help="Base URL for the API that generated MCP operations should call.",
    )
    parser.add_argument(
        "--spec-url",
        default=getenv("API_SPEC_URL", DEFAULT_API_SPEC_URL),
        help="URL to an OpenAPI JSON or YAML document.",
    )
    parser.add_argument(
        "--spec-path",
        default=getenv("API_SPEC_PATH"),
        help="Local path to an OpenAPI JSON or YAML document. Takes precedence over --spec-url.",
    )
    parser.add_argument(
        "--include-tags",
        default=getenv("INCLUDE_TAGS"),
        help="Comma-separated OpenAPI tags to expose.",
    )
    parser.add_argument(
        "--exclude-tags",
        default=getenv("EXCLUDE_TAGS", "admin"),
        help="Comma-separated OpenAPI tags to hide.",
    )
    parser.add_argument(
        "--no-validate-output",
        action="store_true",
        default=not parse_bool(getenv("VALIDATE_OUTPUT"), True),
        help="Disable FastMCP response validation for generated operations.",
    )
    parser.add_argument(
        "--auth-type",
        choices=["none", "basic", "bearer", "api_key"],
        default=getenv("AUTH_TYPE", "none"),
    )
    parser.add_argument("--auth-username", default=getenv("AUTH_USERNAME"))
    parser.add_argument("--auth-password", default=getenv("AUTH_PASSWORD"))
    parser.add_argument("--auth-token", default=getenv("AUTH_TOKEN"))
    parser.add_argument("--auth-api-key", default=getenv("AUTH_API_KEY"))
    parser.add_argument("--auth-api-key-name", default=getenv("AUTH_API_KEY_NAME", "X-API-Key"))
    parser.add_argument(
        "--auth-api-key-in",
        choices=["header", "query", "cookie"],
        default=getenv("AUTH_API_KEY_IN", "header"),
    )
    parser.add_argument(
        "--transport",
        choices=["stdio", "http"],
        default=getenv("MCP_TRANSPORT", getenv("SERVER_TRANSPORT", "stdio")),
    )
    parser.add_argument(
        "--host",
        default=getenv("MCP_HOST", getenv("SERVER_HOST", "127.0.0.1")),
        help="Host for Streamable HTTP transport.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(getenv("MCP_PORT", getenv("SERVER_PORT", "9000"))),
        help="Port for Streamable HTTP transport.",
    )
    parser.add_argument(
        "--log-level",
        default=getenv("LOG_LEVEL", "INFO"),
        help="Reserved for client configuration parity.",
    )
    return parser


def load_json_or_yaml(text: str, source: str) -> dict[str, Any]:
    if source.endswith((".yaml", ".yml")):
        try:
            import yaml
        except ImportError as exc:
            print(
                "YAML OpenAPI specs require PyYAML. Install requirements.txt first.",
                file=sys.stderr,
            )
            raise SystemExit(1) from exc
        data = yaml.safe_load(text)
    else:
        data = json.loads(text)

    if not isinstance(data, dict):
        print(f"OpenAPI spec at {source} did not contain a JSON/YAML object.", file=sys.stderr)
        raise SystemExit(1)
    return data


def load_openapi_spec(spec_url: str | None, spec_path: str | None) -> dict[str, Any]:
    if spec_path:
        path = Path(spec_path).expanduser()
        try:
            return load_json_or_yaml(path.read_text(encoding="utf-8"), path.name)
        except OSError as exc:
            print(f"Could not read local OpenAPI spec at {path}: {exc}", file=sys.stderr)
            raise SystemExit(1) from exc

    if not spec_url:
        print("Provide either --spec-url/API_SPEC_URL or --spec-path/API_SPEC_PATH.", file=sys.stderr)
        raise SystemExit(1)

    try:
        response = httpx.get(spec_url, timeout=10.0)
        response.raise_for_status()
        return load_json_or_yaml(response.text, spec_url)
    except httpx.HTTPError as exc:
        print(
            "Could not load the OpenAPI spec.\n"
            f"Expected a spec at: {spec_url}\n"
            "For the bundled calculator demo, start it with: "
            "uvicorn api_server:app --reload --port 8000\n"
            f"Original error: {exc}",
            file=sys.stderr,
        )
        raise SystemExit(1) from exc


def operation_items(spec: dict[str, Any]):
    for path, methods in spec.get("paths", {}).items():
        if not isinstance(methods, dict):
            continue
        for method, operation in list(methods.items()):
            if method.lower() not in {"get", "post", "put", "patch", "delete", "head", "options"}:
                continue
            if isinstance(operation, dict):
                yield path, method.lower(), operation


def filter_openapi_spec(
    spec: dict[str, Any], include_tags: list[str], exclude_tags: list[str]
) -> dict[str, Any]:
    filtered = copy.deepcopy(spec)
    include = set(include_tags)
    exclude = set(exclude_tags)

    for path, methods in list(filtered.get("paths", {}).items()):
        if not isinstance(methods, dict):
            continue

        for method, operation in list(methods.items()):
            if not isinstance(operation, dict):
                continue
            tags = set(operation.get("tags", []))
            hidden_by_include = bool(include) and not tags.intersection(include)
            hidden_by_exclude = bool(exclude) and bool(tags.intersection(exclude))
            if hidden_by_include or hidden_by_exclude:
                del methods[method]

        if not methods:
            del filtered["paths"][path]

    return filtered


def enrich_operation_descriptions(spec: dict[str, Any]) -> None:
    for _path, _method, operation in operation_items(spec):
        additions: list[str] = []

        parameters = operation.get("parameters", [])
        if parameters:
            names = [
                f"{param.get('name')} ({param.get('in')})"
                for param in parameters
                if isinstance(param, dict) and param.get("name")
            ]
            if names:
                additions.append("Parameters: " + ", ".join(names) + ".")

        responses = operation.get("responses", {})
        if isinstance(responses, dict) and responses:
            additions.append("Responses: " + ", ".join(str(code) for code in responses.keys()) + ".")

        if not additions:
            continue

        description = operation.get("description") or operation.get("summary") or ""
        suffix = " ".join(additions)
        operation["description"] = f"{description}\n\n{suffix}".strip()


def get_queryless_get_paths(spec: dict[str, Any]) -> list[str]:
    paths: list[str] = []
    for path, method, operation in operation_items(spec):
        if method != "get":
            continue
        parameters = operation.get("parameters", [])
        has_query_params = any(
            isinstance(param, dict) and param.get("in") == "query" for param in parameters
        )
        if not has_query_params:
            paths.append(path)
    return paths


def regex_for_openapi_path(path: str) -> str:
    escaped = []
    in_param = False
    for char in path:
        if char == "{":
            in_param = True
            escaped.append(r"[^/]+")
        elif char == "}":
            in_param = False
        elif not in_param:
            escaped.append("\\" + char if char in r".^$*+?{}[]\|()" else char)
    return "^" + "".join(escaped) + "$"


def build_route_maps(spec: dict[str, Any]) -> list[RouteMap]:
    route_maps = [RouteMap(pattern=r"^/admin/.*", mcp_type=MCPType.EXCLUDE)]
    for path in get_queryless_get_paths(spec):
        route_maps.append(
            RouteMap(methods=["GET"], pattern=regex_for_openapi_path(path), mcp_type=MCPType.RESOURCE)
        )
    return route_maps


def build_http_client(args: argparse.Namespace) -> httpx.AsyncClient:
    headers: dict[str, str] = {}
    params: dict[str, str] = {}
    cookies: dict[str, str] = {}
    auth: httpx.Auth | None = None

    if args.auth_type == "basic":
        auth = httpx.BasicAuth(args.auth_username or "", args.auth_password or "")
    elif args.auth_type == "bearer" and args.auth_token:
        headers["Authorization"] = f"Bearer {args.auth_token}"
    elif args.auth_type == "api_key" and args.auth_api_key:
        if args.auth_api_key_in == "query":
            params[args.auth_api_key_name] = args.auth_api_key
        elif args.auth_api_key_in == "cookie":
            cookies[args.auth_api_key_name] = args.auth_api_key
        else:
            headers[args.auth_api_key_name] = args.auth_api_key

    return httpx.AsyncClient(
        base_url=args.api_base_url,
        auth=auth,
        headers=headers,
        params=params,
        cookies=cookies,
    )


def create_mcp(args: argparse.Namespace) -> FastMCP:
    spec = load_openapi_spec(args.spec_url, args.spec_path)
    spec = filter_openapi_spec(
        spec,
        include_tags=parse_csv(args.include_tags),
        exclude_tags=parse_csv(args.exclude_tags),
    )
    enrich_operation_descriptions(spec)

    return FastMCP.from_openapi(
        openapi_spec=spec,
        client=build_http_client(args),
        name=args.api_name,
        route_maps=build_route_maps(spec),
        validate_output=not args.no_validate_output,
    )


def main() -> None:
    args = build_parser().parse_args()
    mcp = create_mcp(args)

    if args.transport == "http":
        mcp.run(transport="http", host=args.host, port=args.port)
    else:
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
