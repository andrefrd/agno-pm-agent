"""
Smoke test para validar os agentes da Sprint 2.
Testa cada agente isoladamente com inputs controlados.
"""
import asyncio
import sys
from pathlib import Path

# Garantir que o diretório raiz do projeto está no path
_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)


async def test_linear_ops():
    """Story 2.1: Linear Ops Agent deve consultar o Linear via MCP."""
    from agno.agent import Agent
    from agno.models.openai import OpenAIChat
    from agno.tools.mcp import MCPTools
    from app.core.settings import settings

    print("=" * 60)
    print("  Story 2.1: Linear Operations Agent")
    print("=" * 60)

    _PROMPT = (Path(__file__).resolve().parent.parent / "app" / "prompts" / "linear_ops.md").read_text()

    header_provider = None
    if settings.linear_api_key:
        header_provider = lambda: {"Authorization": f"Bearer {settings.linear_api_key}"}

    async with MCPTools(
        url=settings.linear_mcp_url,
        transport="streamable-http",
        header_provider=header_provider,
        include_tools=[
            "list_issues", "get_issue", "save_issue",
            "list_projects", "get_project", "list_cycles",
            "list_teams", "get_team", "list_users",
            "list_issue_statuses", "get_issue_status",
            "list_issue_labels", "save_comment", "list_comments",
        ],
    ) as linear_tools:
        agent = Agent(
            name="Linear Operations Agent",
            role="Opera o Linear via MCP server oficial",
            model=OpenAIChat(id=settings.model_worker, api_key=settings.openai_api_key),
            instructions=_PROMPT,
            tools=[linear_tools],
            markdown=True,
        )

        print("\n📤 Perguntando: 'Liste meus projetos no Linear'\n")
        response = await agent.arun("Liste meus projetos no Linear")
        print(response.content)

    print("\n✅ Linear Ops Agent respondeu com sucesso!")


async def test_reporting():
    """Story 2.2: Reporting Agent deve gerar narrativa a partir de JSON fake."""
    from app.agents.reporting_agent import build_reporting_agent

    print("\n" + "=" * 60)
    print("  Story 2.2: Reporting Agent")
    print("=" * 60)

    agent = build_reporting_agent()

    fake_issues = """
    [
        {"identifier": "PROJ-1", "title": "Setup CI/CD", "state": {"name": "Done"}, "assignee": {"name": "Ana"}, "priority": 2},
        {"identifier": "PROJ-2", "title": "Auth module", "state": {"name": "In Progress"}, "assignee": {"name": "Carlos"}, "priority": 1, "dueDate": "2025-01-01T00:00:00Z"},
        {"identifier": "PROJ-3", "title": "Dashboard API", "state": {"name": "Backlog"}, "assignee": null, "priority": 3},
        {"identifier": "PROJ-4", "title": "Payment integration", "state": {"name": "Blocked"}, "assignee": {"name": "Ana"}, "priority": 1, "labels": {"nodes": [{"name": "blocker"}]}}
    ]
    """

    print("\n📤 Pedindo relatório executivo com 4 issues fake\n")
    response = await agent.arun(
        f"Gere um relatório executivo em português para o projeto 'Mobile App'. Dados:\n{fake_issues}"
    )
    print(response.content)
    print("\n✅ Reporting Agent respondeu com sucesso!")


async def test_docx_pdf_rendering():
    """Story 2.3: Renderers de DOCX e PDF devem gerar bytes válidos."""
    from app.tools.reports.builders import build_report_context
    from app.tools.documents.docx_renderer import render_docx_report
    from app.tools.documents.pdf_renderer import render_pdf_report

    print("\n" + "=" * 60)
    print("  Story 2.3: Document Renderers (DOCX + PDF)")
    print("=" * 60)

    fake_issues = [
        {"identifier": "PROJ-1", "title": "Setup CI/CD", "state": {"name": "Done"}, "assignee": {"name": "Ana"}, "priority": 2},
        {"identifier": "PROJ-2", "title": "Auth module", "state": {"name": "In Progress"}, "assignee": {"name": "Carlos"}, "priority": 1},
    ]

    context = build_report_context(
        project_name="Mobile App",
        cycle_name="Sprint 3",
        issues=fake_issues,
        narrative="O projeto avança conforme o planejado. A autenticação está em progresso com previsão de conclusão na próxima semana.",
    )

    print("\n📄 Gerando DOCX...")
    docx_bytes = render_docx_report(context)
    print(f"  ✅ DOCX gerado: {len(docx_bytes)} bytes")

    print("📄 Gerando PDF...")
    pdf_bytes = render_pdf_report(context)
    print(f"  ✅ PDF gerado: {len(pdf_bytes)} bytes")

    # Validar que são formatos válidos
    assert docx_bytes[:2] == b"PK", "DOCX deveria começar com PK (zip)"
    assert pdf_bytes[:5] == b"%PDF-", "PDF deveria começar com %PDF-"
    print("\n✅ Ambos os formatos são válidos!")


async def main():
    print("\n🚀 Sprint 2 - Smoke Tests\n")

    # Test renderers first (no external deps)
    await test_docx_pdf_rendering()

    # Test reporting agent (needs OpenAI)
    await test_reporting()

    # Test linear ops (needs OpenAI + Linear MCP)
    await test_linear_ops()

    print("\n" + "=" * 60)
    print("  🎉 SPRINT 2 COMPLETA — Todos os testes passaram!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
