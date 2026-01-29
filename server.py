from fastmcp import FastMCP
from typing import Dict

mcp = FastMCP("My First MCP Server")

call_count = 0

@mcp.tool()
def add(a: int, b: int) -> int:
    return a + b

@mcp.tool()
def add_structured(a: int, b: int) -> Dict[str, int]:
    return {"a": a, "b": b, "result": a + b}

@mcp.tool()
def counted_add(a: int, b: int) -> dict:
    global call_count
    call_count += 1
    return {
        "inputs": {"a": a, "b": b},
        "result": a + b,
        "call_count": call_count
    }

@mcp.resource("fp://about")
def about() -> str:
    return "This is a simple MCP server implemented with FastMCP."

@mcp.resource("fp://stats")
def stats() -> dict:
    return {
        "server_name": "My First MCP Server",
        "call_count": call_count
    }

@mcp.prompt()
def explain_mcp_laymans_terms(topic: str) -> str:
    return f"Explain {topic} like I'm five, using a simple analogy and a 3-step example."

if __name__ == "__main__":
    mcp.run()