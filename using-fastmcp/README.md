# mcp-py

Learning MCP (Model Context Protocol) development with Python.

## What is MCP?

The **Model Context Protocol** is an open standard by Anthropic that lets AI models (like Claude) connect to external tools and data sources through a unified interface. An MCP server exposes **tools**, **resources**, and **prompts** that a client (host) can discover and call.

## Project Structure

```
mcp-py/
├── venv/               # Python virtual environment
├── requirements.txt    # Dependencies
├── mcp-calculator.py   # MCP server: calculator tools
└── README.md
```

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Running the Calculator Server

```bash
python mcp-calculator.py
```

The server runs over **stdio** transport — it reads JSON-RPC messages from stdin and writes responses to stdout. This is the standard transport for local MCP servers.

## Available Tools

| Tool       | Description                        |
|------------|------------------------------------|
| `add`      | Add two numbers                    |
| `subtract` | Subtract b from a                  |
| `multiply` | Multiply two numbers               |
| `divide`   | Divide a by b (errors on zero)     |

## Concepts Covered

- `FastMCP` — high-level MCP server framework
- `@mcp.tool()` decorator — expose Python functions as MCP tools
- `stdio` transport — communicate via standard input/output
