"""
Gerencia o ciclo de vida das conexões MCP para toda a aplicação.
Abre no startup, fecha no shutdown, reusa entre requests.
"""
from contextlib import AsyncExitStack
from agno.tools.mcp import MCPTools
from app.core.settings import settings


class MCPManager:
    def __init__(self):
        self._stack = None
        
        self.linear = MCPTools(
            url=settings.linear_mcp_url,
            transport="streamable-http",
            header_provider=lambda: {"Authorization": f"Bearer {settings.linear_api_key}"} if settings.linear_api_key else None
        )

    async def start(self):
        """Inicia a conexão com todos os MCPs"""
        if self._stack is None:
            self._stack = AsyncExitStack()
            await self._stack.enter_async_context(self.linear)
            
            # Monkey-patch para contornar bug do Agno com ferramentas MCP que exigem o parâmetro 'team'.
            # O framework Agno usa injecao baseada em kwargs e o parâmetro 'team' bate de frente com o 'Team' da nossa arquitetura.
            for name, f in self.linear.functions.items():
                if f.parameters and "properties" in f.parameters:
                    # Renomeia no schema que vai para a LLM
                    if "team" in f.parameters["properties"]:
                        f.parameters["properties"]["mcp_team_id"] = f.parameters["properties"].pop("team")
                        if "required" in f.parameters and "team" in f.parameters["required"]:
                            f.parameters["required"].remove("team")
                            f.parameters["required"].append("mcp_team_id")
                
                original_entrypoint = f.entrypoint
                
                # Criamos um wrapper que lida com os args livre de keywords colidentes.
                async def patched_entrypoint(tool_name=name, __original=original_entrypoint, **kwargs):
                    # Remove injeções do Agno
                    for key in ["agent", "team", "run_context"]:
                        kwargs.pop(key, None)
                    # Reverte o nome de mcp_team_id de volta para team para o MCP
                    if "mcp_team_id" in kwargs:
                        kwargs["team"] = kwargs.pop("mcp_team_id")
                        
                    # Chama diretamente o call_tool do session do MCP para bypassar o call_tool do Agno que tem "team" engessado
                    try:
                        session = self.linear.session
                        result = await session.call_tool(tool_name, kwargs)
                        if result.isError:
                            return f"Error from MCP: {result.content}"
                        resp = ""
                        for c in result.content:
                            resp += getattr(c, "text", str(c)) + "\n"
                        return resp.strip()
                    except Exception as e:
                        return f"Error: {e}"
                        
                f.entrypoint = patched_entrypoint

    async def stop(self):
        if self._stack is not None:
            await self._stack.aclose()
            self._stack = None


mcp_manager = MCPManager()
