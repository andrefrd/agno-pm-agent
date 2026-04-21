"""
Ponto central do AgentOS — configura o runtime com:
- DB Postgres para sessões dos agentes
- Team de PM como membro principal
- Lifecycle do MCP Manager
"""
from contextlib import asynccontextmanager
from agno.os import AgentOS
from agno.db.postgres import PostgresDb
from app.core.settings import settings
from app.core.mcp_manager import mcp_manager


@asynccontextmanager
async def _lifespan(app):
    """Sobe o MCP antes de qualquer request; fecha no shutdown."""
    await mcp_manager.start()
    yield
    await mcp_manager.stop()


def build_agent_os() -> AgentOS:
    """Constrói a instância do AgentOS."""
    # Importação lazy para garantir que settings já foi carregado
    from app.teams.project_management_team import build_team

    db = None
    if settings.agentos_db_url:
        db = PostgresDb(db_url=settings.agentos_db_url)

    agent_os = AgentOS(
        name="DevPM OS",
        description="Agente de gestão de projetos de desenvolvimento",
        teams=[build_team()],
        db=db,
        lifespan=_lifespan,
        auto_provision_dbs=True,
    )
    return agent_os
