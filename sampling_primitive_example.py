from typing import Dict
from fastmcp import FastMCP, Context

mcp = FastMCP("My First MCP Server")

@mcp.tool()
async def summarize_text(ctx: Context, text: str) -> Dict[str, str]:
    """
    Summarize input text using the client's LLM via sampling.
    """
    completion = await ctx.sample(
        prompt=f"Summarize the following text in 3 bullet points:\n\n{text}"
    )

    return {
        "original_length": len(text),
        "summary": completion
    }