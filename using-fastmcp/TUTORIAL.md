# MCP Development Tutorial — From Zero to Your First Server

## Table of Contents

1. [What is MCP?](#1-what-is-mcp)
2. [How MCP Works](#2-how-mcp-works)
3. [Key Concepts](#3-key-concepts)
4. [Transport Layers](#4-transport-layers)
5. [Your Project Setup](#5-your-project-setup)
6. [Building the Calculator Server — Line by Line](#6-building-the-calculator-server--line-by-line)
7. [Testing with MCP Inspector](#7-testing-with-mcp-inspector)
8. [The JSON-RPC Protocol Under the Hood](#8-the-json-rpc-protocol-under-the-hood)
9. [Adding More Tools](#9-adding-more-tools)
10. [What's Next](#10-whats-next)

---

## 1. What is MCP?

**Model Context Protocol (MCP)** is an open standard created by Anthropic that allows AI models (like Claude) to securely connect to external data sources and tools.

Think of it this way:

```
┌─────────────────────┐        MCP         ┌─────────────────────┐
│   AI Host / Client  │ ◄────────────────► │     MCP Server      │
│  (Claude, Copilot)  │   JSON-RPC over    │  (your Python app)  │
│                     │   stdio / HTTP     │                     │
└─────────────────────┘                    └─────────────────────┘
```

Before MCP, every AI integration was custom-built — one-off plugins, proprietary APIs, ad-hoc glue code. MCP standardises the interface so any MCP-compatible client can talk to any MCP-compatible server without bespoke integration work.

---

## 2. How MCP Works

MCP follows a **client-server architecture**:

| Role | Responsibility |
|------|---------------|
| **Host** | The AI application (e.g. Claude Desktop, VS Code Copilot). Manages the connection. |
| **Client** | Lives inside the host. Maintains a 1-to-1 connection with a server. |
| **Server** | Your program. Exposes tools, resources, and prompts to the AI. |

The communication flow:

```
Host starts your server as a subprocess
        │
        ▼
Client sends: initialize  ──►  Server replies: capabilities
        │
        ▼
Client sends: tools/list  ──►  Server replies: [add, subtract, ...]
        │
        ▼
AI decides to call add(2, 3)
        │
        ▼
Client sends: tools/call   ──►  Server executes add(2,3) → returns 5
        │
        ▼
AI receives result and continues its response
```

Everything is **JSON-RPC 2.0** messages — simple request/response pairs over a transport channel.

---

## 3. Key Concepts

### Tools
A **tool** is a function your server exposes. The AI can discover and call it.

```python
@mcp.tool()
def add(a: float, b: float) -> float:
    """Add two numbers."""
    return a + b
```

The decorator does three things automatically:
- Registers the function as an MCP tool
- Generates a JSON Schema from the type hints (`a: float`, `b: float`)
- Uses the docstring as the tool's description (the AI reads this to decide when to call it)

### Resources
A **resource** is read-only data the AI can access — like a file, database row, or API response. Resources have a URI scheme.

```python
@mcp.resource("file://data.txt")
def get_data() -> str:
    return open("data.txt").read()
```

### Prompts
A **prompt** is a reusable message template the AI can request.

```python
@mcp.prompt()
def greet(name: str) -> str:
    return f"Please greet the user named {name} warmly."
```

---

## 4. Transport Layers

MCP supports two transports:

### stdio (Standard Input/Output)
- The host **launches your server as a subprocess**
- Communication happens via stdin/stdout pipes
- Best for: local tools, development, desktop apps

```
Host process
  └── spawns → python mcp-calculator.py
                   stdin  ◄── JSON-RPC requests
                   stdout ──► JSON-RPC responses
```

### HTTP with SSE (Server-Sent Events)
- Your server runs as an HTTP server
- The client connects over the network
- Best for: remote servers, multi-client setups, cloud deployment

This project uses **stdio** — simpler and great for learning.

---

## 5. Your Project Setup

```
mcp-py/
├── venv/               ← isolated Python environment
├── requirements.txt    ← mcp[cli]
├── mcp-calculator.py   ← your MCP server
├── inspect.sh          ← launch MCP Inspector
└── TUTORIAL.md         ← this file
```

### Activate the environment

```bash
source venv/bin/activate
```

### What `mcp[cli]` gives you

- `mcp` — the core SDK (server framework, protocol types)
- `fastmcp` — high-level API (the `@mcp.tool()` decorator)
- `mcp` CLI — run and inspect servers from the terminal

---

## 6. Building the Calculator Server — Line by Line

```python
from mcp.server.fastmcp import FastMCP
```
Import `FastMCP` — this is the high-level server class. It hides all the JSON-RPC plumbing.

```python
mcp = FastMCP("calculator")
```
Create a server instance. `"calculator"` is the server name — the client sees this during the `initialize` handshake.

```python
@mcp.tool()
def add(a: float, b: float) -> float:
    """Add two numbers."""
    return a + b
```

The `@mcp.tool()` decorator:
1. Inspects the function signature → builds a JSON Schema
2. Reads the docstring → creates the tool description
3. Registers a handler that calls this function when the client sends `tools/call`

The generated schema for `add` looks like this (what the AI actually sees):
```json
{
  "name": "add",
  "description": "Add two numbers.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "a": { "type": "number" },
      "b": { "type": "number" }
    },
    "required": ["a", "b"]
  }
}
```

```python
if __name__ == "__main__":
    mcp.run(transport="stdio")
```
Start the server. `transport="stdio"` means it reads JSON-RPC from stdin and writes responses to stdout. The server runs in an event loop, waiting for messages.

---

## 7. Testing with MCP Inspector

MCP Inspector is a visual browser-based tool to test your server interactively.

### Run it

```bash
./inspect.sh
```

This runs:
```
npx @modelcontextprotocol/inspector  venv/bin/python  mcp-calculator.py
```

- `npx` downloads and runs the inspector (no install needed)
- The inspector spawns your Python script as a subprocess
- Opens `http://localhost:5173` in your browser

### In the browser UI

1. **Tools tab** — lists all registered tools (`add`, `subtract`, etc.)
2. Click a tool → fill in arguments → click **Run**
3. See the raw JSON-RPC request and response
4. **Resources tab** — lists resources (none yet)
5. **Prompts tab** — lists prompt templates (none yet)

The inspector is the fastest way to verify your server works before connecting a real AI client.

---

## 8. The JSON-RPC Protocol Under the Hood

Every message between client and server is a JSON object. Here's what actually flows through stdio:

**Client → Server: list tools**
```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/list",
  "params": {}
}
```

**Server → Client: tool list**
```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "tools": [
      {
        "name": "add",
        "description": "Add two numbers.",
        "inputSchema": { ... }
      }
    ]
  }
}
```

**Client → Server: call a tool**
```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "add",
    "arguments": { "a": 3, "b": 4 }
  }
}
```

**Server → Client: result**
```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "content": [
      { "type": "text", "text": "7.0" }
    ]
  }
}
```

You don't write any of this manually — `FastMCP` handles it. But knowing the protocol helps you debug and understand error messages.

---

## 9. Adding More Tools

Here are some examples to extend your server:

### Tool with validation

```python
@mcp.tool()
def safe_sqrt(n: float) -> float:
    """Return the square root of n. n must be non-negative."""
    if n < 0:
        raise ValueError(f"Cannot take square root of negative number: {n}")
    return n ** 0.5
```

Raising a `ValueError` sends an error response back to the client — the AI sees the error message and can respond accordingly.

### Tool with multiple return values (structured output)

```python
from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel

class DivisionResult(BaseModel):
    quotient: float
    remainder: float

@mcp.tool()
def divmod_tool(a: int, b: int) -> DivisionResult:
    """Return the quotient and remainder of a divided by b."""
    if b == 0:
        raise ValueError("Cannot divide by zero.")
    return DivisionResult(quotient=a // b, remainder=a % b)
```

### Resource example

```python
@mcp.resource("math://constants")
def math_constants() -> str:
    """Expose common math constants."""
    return "pi=3.14159265358979\ne=2.71828182845904\nphi=1.61803398874989"
```

### Prompt example

```python
@mcp.prompt()
def math_tutor(topic: str) -> str:
    """Generate a math tutoring prompt."""
    return f"You are a patient math tutor. Explain '{topic}' step by step with examples."
```

---

## 10. What's Next

Once you're comfortable with this server, here are natural next steps:

| Step | What to learn |
|------|--------------|
| **Connect to Claude Desktop** | Add your server to `claude_desktop_config.json` |
| **Add resources** | Expose files or database data |
| **Add prompts** | Create reusable instruction templates |
| **HTTP transport** | Make your server accessible over a network |
| **Authentication** | Secure your server with OAuth 2.0 (MCP spec) |
| **Sampling** | Let your server request AI completions (advanced) |

### Connect to Claude Desktop

Edit `~/.config/Claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "calculator": {
      "command": "/home/soumen/Documents/porasuno/mcp-py/venv/bin/python",
      "args": ["/home/soumen/Documents/porasuno/mcp-py/mcp-calculator.py"]
    }
  }
}
```

Restart Claude Desktop — it will pick up your server automatically. You can then say _"What is 1234 multiplied by 5678?"_ and Claude will call your `multiply` tool.

---

## Quick Reference

```bash
# Activate environment
source venv/bin/activate

# Run the server manually (for testing raw JSON-RPC)
python mcp-calculator.py

# Run with MCP Inspector (browser UI)
./inspect.sh

# List installed packages
pip list | grep mcp
```

---

*MCP Specification: https://spec.modelcontextprotocol.io*
*Python SDK: https://github.com/modelcontextprotocol/python-sdk*
