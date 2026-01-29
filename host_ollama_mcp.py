import asyncio
import json
from typing import Any, Dict, List

import ollama

# MCP Python client (stdio)
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

OLLAMA_MODEL = "gpt-oss:20b"

def content_to_text(content: Any) -> str:
    """
    MCP tool results often return a list of content parts like:
      [TextContent(type='text', text='...'), ...]
    Convert whatever we get into a plain string safe to pass to Ollama.
    """
    if content is None:
        return ""

    # If it's already a string
    if isinstance(content, str):
        return content

    # If it's a list/tuple of content parts
    if isinstance(content, (list, tuple)):
        parts = []
        for item in content:
            # Common MCP content part has .text
            text = getattr(item, "text", None)
            if text is not None:
                parts.append(text)
                continue

            # Sometimes content parts have .data or are dict-like
            if isinstance(item, dict):
                parts.append(json.dumps(item))
                continue

            parts.append(str(item))
        return "\n".join(parts)

    # If it's a dict, JSON it
    if isinstance(content, dict):
        return json.dumps(content)

    # Fallback
    return str(content)


def mcp_tools_to_ollama_tools(mcp_tools):
    """
    Accepts MCP tools that may be Tool objects or dicts.
    Produces Ollama/OpenAI-style tool definitions.
    """
    out = []

    for t in mcp_tools:
        # Tool might be an object (Tool) or a dict depending on MCP package version
        name = getattr(t, "name", None) or (t.get("name") if isinstance(t, dict) else None)
        description = getattr(t, "description", None) or (t.get("description") if isinstance(t, dict) else "") or ""
        input_schema = getattr(t, "inputSchema", None) or (t.get("inputSchema") if isinstance(t, dict) else None)

        if input_schema is None:
            input_schema = {"type": "object", "properties": {}}

        out.append(
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": description,
                    "parameters": input_schema,
                },
            }
        )

    return out

def extract_tool_calls(ollama_response: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Ollama /api/chat responses commonly put tool calls at:
      response["message"]["tool_calls"]
    Each call often resembles:
      {"function": {"name": "...", "arguments": {...}}}
    We make this tolerant to slight variations.
    """
    msg = ollama_response.get("message") or {}
    calls = msg.get("tool_calls") or []
    norm = []
    for c in calls:
        fn = c.get("function") or {}
        name = fn.get("name") or c.get("name")
        args = fn.get("arguments") or c.get("arguments") or {}
        # Some models return arguments as JSON string
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except json.JSONDecodeError:
                args = {"_raw": args}
        if name:
            norm.append({"name": name, "arguments": args})
    return norm

async def main():
    # Spawn MCP server as a subprocess and connect over stdio
    server_params = StdioServerParameters(
        command="python",
        args=["server.py"],
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            # Fetch tools from MCP server
            tools_result = await session.list_tools()
            # tools_result.tools is common; fall back to dict access if needed
            mcp_tools = getattr(tools_result, "tools", None) or tools_result.get("tools", [])
            ollama_tools = mcp_tools_to_ollama_tools(mcp_tools)

            # Start conversation
            messages: List[Dict[str, Any]] = [
                {
                    "role": "system",
                    "content": (
                        "You are a helpful assistant. "
                        "If a tool can help, call it. "
                        "When you call tools, use correct argument types."
                    ),
                }
            ]

            print("\nConnected. Type a prompt (Ctrl+C to quit).\n")

            while True:
                user_text = input("> ").strip()
                if not user_text:
                    continue

                messages.append({"role": "user", "content": user_text})

                # Tool-calling loop
                for _ in range(8):  # safety cap to prevent infinite loops
                    resp = ollama.chat(
                        model=OLLAMA_MODEL,
                        messages=messages,
                        tools=ollama_tools,
                    )

                    tool_calls = extract_tool_calls(resp)

                    if not tool_calls:
                        # Final answer
                        assistant_text = (resp.get("message") or {}).get("content") or ""
                        print(f"\n{assistant_text}\n")
                        messages.append({"role": "assistant", "content": assistant_text})
                        break

                    # Record the assistant message that contained tool calls (content may be empty)
                    assistant_msg = resp.get("message") or {}
                    messages.append(
                        {
                            "role": "assistant",
                            "content": assistant_msg.get("content") or "",
                            "tool_calls": assistant_msg.get("tool_calls") or [],
                        }
                    )

                    # Execute each tool call against MCP
                    for call in tool_calls:
                        name = call["name"]
                        args = call["arguments"]

                        # Human-in-the-loop approval
                        print(f"\nLLM wants to call: {name}({args})")
                        confirm = input("Approve? [y/n]: ").strip().lower()

                        if confirm != "y":
                            messages.append({
                                "role": "assistant",
                                "content": f"Tool call {name} was rejected by a human operator."
                            })
                            continue

                        tool_result = await session.call_tool(name, args)

                        raw_content = getattr(tool_result, "content", None)
                        if raw_content is None:
                            raw_content = str(tool_result)

                        tool_text = content_to_text(raw_content)

                        messages.append(
                            {
                                "role": "tool",
                                "name": name,
                                "content": tool_text,
                            }
                        )
                else:
                    print("\n(Stopped: too many tool iterations)\n")

if __name__ == "__main__":
    asyncio.run(main())