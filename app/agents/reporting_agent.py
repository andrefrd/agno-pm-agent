from pathlib import Path
from agno.agent import Agent
from agno.models.openai import OpenAIChat
from app.core.settings import settings
from app.tools.reports.builders import compute_metrics, build_report_context

_PROMPT = (Path(__file__).parent.parent / "prompts" / "reporting.md").read_text()


def build_reporting_agent() -> Agent:
    return Agent(
        name="Reporting Agent",
        role="Sintetiza dados do Linear em narrativa gerencial",
        model=OpenAIChat(
            id=settings.model_orchestrator,  # narrativa precisa de qualidade
            api_key=settings.openai_api_key,
        ),
        instructions=_PROMPT,
        tools=[compute_metrics, build_report_context],
        markdown=True,
    )
