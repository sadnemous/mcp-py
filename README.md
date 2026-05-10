# mcp-py

Two small MCP learning examples:

## using-fastmcp

The original calculator prototype. It uses the official MCP SDK style:

```python
from mcp.server.fastmcp import FastMCP
```

Each MCP tool is written directly with `@mcp.tool()`.

## openapi-mcp

An equivalent calculator example generated from an OpenAPI spec:

```python
from fastmcp import FastMCP

mcp = FastMCP.from_openapi(...)
```

This version starts with HTTP API operations and lets FastMCP convert those
OpenAPI operations into MCP tools. The HTTP API is mocked in-process with
`httpx.MockTransport` so you can focus on how OpenAPI maps to MCP.
