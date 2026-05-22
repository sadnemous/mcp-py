# aws-openapi-mcp

This example follows the AWS Labs OpenAPI MCP Server pattern in a compact,
single-file form. It dynamically creates MCP tools and resources from an
OpenAPI specification so an MCP client can call an existing HTTP API without
hand-written tool wrappers.

By default it still targets the bundled calculator API, but `server.py` can now
wrap any OpenAPI 3.x JSON or YAML spec provided by URL or local path.

## Features

- Dynamic MCP generation from OpenAPI operations with `FastMCP.from_openapi`.
- Intelligent route mapping:
  - `GET` operations without query parameters become MCP resources.
  - `GET` operations with query parameters remain tools, which is usually
    better for search and filtering endpoints.
  - `/admin/*` routes are excluded by default.
- Tag filtering with `INCLUDE_TAGS` / `EXCLUDE_TAGS` or CLI flags.
- Enriched operation descriptions with response codes and parameter names.
- JSON and YAML OpenAPI specs.
- Basic, bearer token, and API key authentication.
- stdio and Streamable HTTP MCP transports.
- Environment-variable and command-line configuration.

## Files

```text
aws-openapi-mcp/
├── api_server.py      # Demo FastAPI calculator API
├── server.py          # Configurable OpenAPI-to-MCP bridge
├── requirements.txt   # Python dependencies
├── README.md          # Quick start
└── TUTORIAL.md        # Deeper walkthrough
```

## Setup

Use Python 3.10 or newer.

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/aws-openapi-mcp
python3.14 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

With `uv`:

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/aws-openapi-mcp
uv venv --python 3.14
source .venv/bin/activate
uv pip install -r requirements.txt
```

## Run the Bundled Calculator Demo

Terminal 1: start the real HTTP API.

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/aws-openapi-mcp
source venv/bin/activate
uvicorn api_server:app --reload --port 8000
```

Terminal 2: start the MCP server over stdio.

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/aws-openapi-mcp
source venv/bin/activate
python server.py
```

Expected MCP surface:

- Tools: `jog`, `biyog`, `customoperation`, `bhag`
- Resources: `get_health`, `list_operations`
- Excluded: `get_admin_stats`

## Wrap a Custom API

Use a remote OpenAPI spec:

```bash
python server.py \
  --api-name myapi \
  --api-url https://api.example.com \
  --spec-url https://api.example.com/openapi.json
```

Use a local spec:

```bash
python server.py \
  --api-name myapi \
  --api-url https://api.example.com \
  --spec-path ./openapi.yaml
```

## Authentication

Basic authentication:

```bash
python server.py \
  --api-url https://api.example.com \
  --spec-url https://api.example.com/openapi.json \
  --auth-type basic \
  --auth-username "$AUTH_USERNAME" \
  --auth-password "$AUTH_PASSWORD"
```

Bearer token:

```bash
python server.py \
  --api-url https://api.example.com \
  --spec-url https://api.example.com/openapi.json \
  --auth-type bearer \
  --auth-token "$AUTH_TOKEN"
```

API key:

```bash
python server.py \
  --api-url https://api.example.com \
  --spec-url https://api.example.com/openapi.json \
  --auth-type api_key \
  --auth-api-key "$AUTH_API_KEY" \
  --auth-api-key-name X-API-Key \
  --auth-api-key-in header
```

## Tag Filtering

Expose only operations with selected tags:

```bash
INCLUDE_TAGS=calculator python server.py
```

Hide selected tags:

```bash
EXCLUDE_TAGS=admin,internal python server.py
```

The default `EXCLUDE_TAGS` is `admin`.

## Streamable HTTP Transport

Start the MCP server as a web service:

```bash
MCP_TRANSPORT=http MCP_HOST=127.0.0.1 MCP_PORT=9000 python server.py
```

The MCP endpoint is:

```text
http://127.0.0.1:9000/mcp
```

## Environment Variables

| Variable | Default | Meaning |
|----------|---------|---------|
| `API_NAME` | `openapi-calculator` | MCP server name |
| `API_BASE_URL` | `http://127.0.0.1:8000` | API base URL used by generated operations |
| `CALCULATOR_API_BASE_URL` | unset | Backward-compatible alias for the demo API URL |
| `API_SPEC_URL` | `http://127.0.0.1:8000/openapi.json` | OpenAPI spec URL |
| `API_SPEC_PATH` | unset | Local OpenAPI spec path; takes precedence over URL |
| `INCLUDE_TAGS` | unset | Comma-separated allow-list of OpenAPI tags |
| `EXCLUDE_TAGS` | `admin` | Comma-separated block-list of OpenAPI tags |
| `AUTH_TYPE` | `none` | `none`, `basic`, `bearer`, or `api_key` |
| `AUTH_USERNAME` | unset | Basic auth username |
| `AUTH_PASSWORD` | unset | Basic auth password |
| `AUTH_TOKEN` | unset | Bearer token |
| `AUTH_API_KEY` | unset | API key value |
| `AUTH_API_KEY_NAME` | `X-API-Key` | Header, query, or cookie key name |
| `AUTH_API_KEY_IN` | `header` | `header`, `query`, or `cookie` |
| `MCP_TRANSPORT` | `stdio` | `stdio` or `http` |
| `MCP_HOST` | `127.0.0.1` | Host for Streamable HTTP |
| `MCP_PORT` | `9000` | Port for Streamable HTTP |
| `VALIDATE_OUTPUT` | `true` | Validate generated operation responses |

## MCP Inspector

Keep the demo API running, then inspect the stdio server:

```bash
npx @modelcontextprotocol/inspector venv/bin/python server.py
```

## VS Code Configuration

For stdio, start the demo API first, then use:

```json
{
  "servers": {
    "aws-openapi-calculator": {
      "type": "stdio",
      "command": "/Users/soumen-macmini/work/ai/mcp-py/aws-openapi-mcp/venv/bin/python",
      "args": [
        "/Users/soumen-macmini/work/ai/mcp-py/aws-openapi-mcp/server.py"
      ],
      "env": {
        "API_NAME": "openapi-calculator",
        "API_BASE_URL": "http://127.0.0.1:8000",
        "API_SPEC_URL": "http://127.0.0.1:8000/openapi.json"
      }
    }
  }
}
```

For Streamable HTTP, start `server.py` with `MCP_TRANSPORT=http` and configure:

```json
{
  "servers": {
    "aws-openapi-calculator-http": {
      "type": "http",
      "url": "http://127.0.0.1:9000/mcp"
    }
  }
}
```

## Notes

This is intentionally smaller than the full AWS Labs package. It implements the
same useful local workflow, but it does not include packaging, Prometheus
metrics, Docker deployment assets, Cognito auth, or multi-spec composition.
