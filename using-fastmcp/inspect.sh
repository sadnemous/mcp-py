#!/usr/bin/env bash
# Run MCP Inspector against the calculator server
# Usage: ./inspect.sh

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="$SCRIPT_DIR/venv/bin/python"

npx @modelcontextprotocol/inspector "$PYTHON" "$SCRIPT_DIR/mcp-calculator.py"
