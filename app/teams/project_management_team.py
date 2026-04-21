from pathlib import Path
from agno.team import Team, TeamMode
from agno.models.openai import OpenAIChat
from app.core.settings import settings
from app.agents.linear_ops_agent import build_linear_ops_agent
from app.agents.reporting_agent import build_reporting_agent
from app.agents.document_agent import build_document_agent

_PROMPT = (Path(__file__).parent.parent / "prompts" / "pm_orchestrator.md").read_text()


def build_team() -> Team:
    return Team(
        name="DevPM Team",
        mode=TeamMode.coordinate,
        model=OpenAIChat(
            id=settings.model_orchestrator,
            api_key=settings.openai_api_key,
        ),
        members=[
            build_linear_ops_agent(),
            build_reporting_agent(),
            build_document_agent(),
        ],
        instructions=_PROMPT,
        markdown=True,
        show_members_responses=True,
        enable_agentic_state=True,
        add_history_to_context=True,
    )
