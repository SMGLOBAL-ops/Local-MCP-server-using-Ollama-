A minimal learning project that demonstrates how to connect Ollama to a local MCP server over STDIO, enabling dynamic tool discovery, explicit tool execution, and a transparent agent loop without hidden abstractions.


## Architecture

```mermaid
flowchart LR
    User --> Host[host_ollama_mcp.py]
    Host -->|chat| Ollama
    Ollama -->|tool calls| Host
    Host -->|STDIO JSON-RPC| MCP[MCP Server]
    MCP -->|tool result| Host
    Host -->|tool message| Ollama
