from pathlib import Path
from agno.agent import Agent
from agno.models.openai import OpenAIChat
from app.core.settings import settings
from app.tools.documents.docx_renderer import render_docx_report
from app.tools.documents.pdf_renderer import render_pdf_report
from app.tools.documents.storage import store_artifact, get_artifact_link

_PROMPT = (Path(__file__).parent.parent / "prompts" / "document.md").read_text()


def build_document_agent() -> Agent:
    return Agent(
        name="Document Agent",
        role="Empacota relatórios em DOCX e PDF",
        model=OpenAIChat(
            id=settings.model_worker,
            api_key=settings.openai_api_key,
        ),
        instructions=_PROMPT,
        tools=[render_docx_report, render_pdf_report, store_artifact, get_artifact_link],
        markdown=True,
    )
