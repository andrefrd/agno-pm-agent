from pathlib import Path
from agno.agent import Agent
from agno.models.openai import OpenAIChat
from app.core.settings import settings
from app.core.mcp_manager import mcp_manager

_PROMPT = (Path(__file__).parent.parent / "prompts" / "linear_ops.md").read_text()


def build_linear_ops_agent() -> Agent:
    """Factory chamada após mcp_manager.start() ter rodado."""
    return Agent(
        name="Linear Operations Agent",
        role="Opera o Linear via MCP server oficial",
        model=OpenAIChat(
            id=settings.model_worker,
            api_key=settings.openai_api_key,
        ),
        instructions=_PROMPT,
        tools=[mcp_manager.linear],  # tools MCP entram como toolkit único
        markdown=True,
    )
