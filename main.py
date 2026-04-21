"""
Entry point — sobe o AgentOS com uvicorn.
"""
import os
from app.core.agent_os import build_agent_os

agent_os = build_agent_os()
app = agent_os.get_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    agent_os.serve(app, host="0.0.0.0", port=port)
