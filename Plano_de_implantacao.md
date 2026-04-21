# DevPM OS — Plano Técnico de Implementação

> Agente de gestão de projetos de desenvolvimento operando via WhatsApp, com Linear MCP, AgentOS e geração de relatórios em DOCX/PDF.

---

## Sumário

1. [Objetivo e escopo](#1-objetivo-e-escopo)
2. [Arquitetura e decisões](#2-arquitetura-e-decisões)
3. [Modelos por agente](#3-modelos-por-agente)
4. [Pré-requisitos e variáveis de ambiente](#4-pré-requisitos-e-variáveis-de-ambiente)
5. [Estrutura de pastas](#5-estrutura-de-pastas)
6. [Dependências — requirements.txt](#6-dependências--requirementstxt)
7. [Banco de dados — schema Supabase](#7-banco-de-dados--schema-supabase)
8. [Código — arquivo por arquivo](#8-código--arquivo-por-arquivo)
9. [Prompts dos agentes](#9-prompts-dos-agentes)
10. [Agentes, Team e Workflow](#10-agentes-team-e-workflow)
11. [Interfaces — WhatsApp e AgentOS](#11-interfaces--whatsapp-e-agentos)
12. [Scheduler](#12-scheduler)
13. [Sequência exata de implementação](#13-sequência-exata-de-implementação)
14. [Deploy no Railway](#14-deploy-no-railway)
15. [Roteiro do vídeo](#15-roteiro-do-vídeo)
16. [Critério de sucesso da v1](#16-critério-de-sucesso-da-v1)

---

## 1. Objetivo e escopo

Construir um sistema multi-agente que opere via WhatsApp e seja capaz de:

- consultar dados do Linear (issues, projetos, ciclos, bloqueios, atrasos);
- agir no Linear (criar, atualizar, comentar issues);
- gerar relatórios executivos e operacionais em DOCX e PDF;
- rodar relatórios agendados (cron semanal).

A v1 cobre quatro capacidades, um canal (WhatsApp), uma fonte externa (Linear) e três formatos de saída (texto no WhatsApp, DOCX, PDF).

**Fora do escopo da v1**: Trigger.dev, Supabase via MCP (usamos SDK direto), múltiplas fontes além do Linear.

---

## 2. Arquitetura e decisões

### 2.1 Tese central

> O agente principal conversa e decide. Os subagentes especializam. As skills executam capacidades reutilizáveis. O AgentOS dá runtime, tracing e scheduler. O WhatsApp é o canal real de operação.

### 2.2 Stack

| Camada | Tecnologia |
|---|---|
| Framework de agentes | Agno SDK |
| Runtime + interfaces | AgentOS |
| LLM | OpenAI GPT-5.4 (família) |
| Deploy | Railway |
| Banco de dados | Supabase Postgres |
| Storage de artefatos | Supabase Storage |
| Fonte operacional | Linear via MCP server oficial (`mcp.linear.app/mcp`) |
| Canais | WhatsApp (Meta Cloud API) · AgentOS Playground · HTTP webhook |
| Agendamento | AgentOS Scheduler (cron nativo) |
| Observabilidade | AgentOS Tracing |
| DOCX | python-docx |
| PDF | WeasyPrint (HTML → PDF via Jinja2) |

### 2.3 Por que Linear MCP e não GraphQL direto

O Linear mantém um servidor MCP hospedado em `https://mcp.linear.app/mcp` com OAuth 2.1 ou autenticação via Bearer token. Ele expõe cerca de 21 tools (`list_issues`, `get_issue`, `create_issue`, `update_issue`, `list_projects`, `list_cycles`, `list_teams`, `list_users`, `create_comment`, etc.).

Vantagens sobre reimplementar em GraphQL:

- manutenção zero — se o Linear mudar a API, o servidor MCP reflete;
- segurança — OAuth 2.1 sem armazenar segredos de workspace do usuário;
- menos código próprio, mais valor no comportamento do agente;
- adicionar outra fonte (GitHub MCP, Notion MCP, Sentry MCP) é uma linha nova no `MCPManager`.

O Agno tem suporte de primeira classe via `MCPTools` e `MultiMCPTools`, com transportes stdio, SSE e streamable HTTP.

### 2.4 Diagrama lógico

```
┌─────────────────────────────────────────────────────────────┐
│  CANAIS DE ENTRADA                                          │
│  WhatsApp · AgentOS Playground · HTTP webhook              │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│  PM ORCHESTRATOR AGENT  (gpt-5.4)                           │
│  classifica intenção · delega · consolida resposta         │
└──────────────────────────┬──────────────────────────────────┘
                           │
                ┌──────────┴──────────┐
                ▼                      ▼
  ┌──────────────────────┐   ┌──────────────────────┐
  │ Linear Ops Agent     │   │ Reporting Agent      │
  │ (gpt-5.4-mini)       │   │ (gpt-5.4)            │
  │                      │   │                      │
  │ tools: Linear MCP    │   │ tools: builders      │
  └──────────────────────┘   └──────────────────────┘
                                      │
                                      ▼
                          ┌──────────────────────┐
                          │ Document Agent       │
                          │ (gpt-5.4-mini)       │
                          │                      │
                          │ tools: docx, pdf,    │
                          │ Supabase Storage     │
                          └──────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│  AGENTOS RUNTIME                                            │
│  Tracing · Scheduler (cron) · WhatsApp iface · Playground  │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│  INFRAESTRUTURA                                             │
│  Railway (deploy) · Supabase (Postgres + Storage) · Linear │
└─────────────────────────────────────────────────────────────┘
```

### 2.5 Regra de decisão — tool vs subagente vs workflow

| Use | Quando |
|---|---|
| **Tool** | ação pontual, fronteira clara, sem raciocínio próprio (ex: `render_pdf_report`) |
| **Subagente** | papel especializado, contexto separado, raciocínio distinto do orquestrador |
| **Workflow** | ordem previsível de passos, pouca autonomia, quase determinístico |

---

## 3. Modelos por agente

Capacidade de raciocínio cresce com a responsabilidade de delegação ou síntese.

| Agente | Modelo | Justificativa |
|---|---|---|
| PM Orchestrator (team leader) | `gpt-5.4` | Classificação de intenção, orquestração multiagente, consolidação |
| Reporting Agent | `gpt-5.4` | Síntese narrativa de qualidade gerencial |
| Linear Operations Agent | `gpt-5.4-mini` | Tool-calling intensivo, pouco raciocínio livre |
| Document Agent | `gpt-5.4-mini` | Encadeia três tools determinísticas |

`gpt-5.4-nano` fica reservado para um intent-classifier opcional em v2.

---

## 4. Pré-requisitos e variáveis de ambiente

### 4.1 Contas necessárias

- OpenAI API (créditos em GPT-5.4 family)
- Linear workspace com acesso administrativo
- Supabase project (Postgres + Storage + bucket criado)
- Meta Developer App com WhatsApp Business API e número verificado
- Railway project

### 4.2 Arquivo `.env`

```bash
# OpenAI
OPENAI_API_KEY=sk-...

# Linear MCP — escolha UMA estratégia de auth
LINEAR_API_KEY=lin_api_...        # opção A: Bearer token estático
# ou deixe vazio para rodar OAuth interativo no primeiro run (opção B)

# Supabase
SUPABASE_URL=https://xxx.supabase.co
SUPABASE_SERVICE_KEY=eyJ...
SUPABASE_STORAGE_BUCKET=artifacts

# WhatsApp Cloud API
WHATSAPP_ACCESS_TOKEN=...
WHATSAPP_PHONE_NUMBER_ID=...
WHATSAPP_VERIFY_TOKEN=...

# AgentOS
AGENTOS_DB_URL=postgresql://postgres:...@xxx.supabase.co:5432/postgres
APP_PUBLIC_URL=https://devpm-os.up.railway.app

# Modelos
MODEL_ORCHESTRATOR=gpt-5.4
MODEL_WORKER=gpt-5.4-mini
MODEL_ROUTER=gpt-5.4-nano

# Linear MCP URL (default fixa, aqui só para documentar)
LINEAR_MCP_URL=https://mcp.linear.app/mcp
```

---

## 5. Estrutura de pastas

```
devpm-os/
├── app/
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── linear_ops_agent.py
│   │   ├── reporting_agent.py
│   │   └── document_agent.py
│   ├── teams/
│   │   ├── __init__.py
│   │   └── project_management_team.py
│   ├── workflows/
│   │   ├── __init__.py
│   │   └── generate_report_workflow.py
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── reports/
│   │   │   ├── __init__.py
│   │   │   └── builders.py
│   │   └── documents/
│   │       ├── __init__.py
│   │       ├── docx_renderer.py
│   │       ├── pdf_renderer.py
│   │       ├── storage.py
│   │       └── templates/
│   │           └── report.html
│   ├── db/
│   │   ├── __init__.py
│   │   └── supabase.py
│   ├── prompts/
│   │   ├── pm_orchestrator.md
│   │   ├── linear_ops.md
│   │   ├── reporting.md
│   │   └── document.md
│   └── os/
│       ├── __init__.py
│       ├── settings.py
│       ├── mcp_manager.py
│       ├── whatsapp_interface.py
│       ├── scheduler.py
│       └── agent_os.py
├── scripts/
│   └── migrations.sql
├── tests/
├── main.py
├── requirements.txt
├── .env.example
├── Dockerfile
└── README.md
```

---

## 6. Dependências — requirements.txt

```txt
agno[os]>=1.0.0
openai>=1.50.0
mcp>=1.0.0
python-docx>=1.1.0
weasyprint>=62.0
jinja2>=3.1.0
supabase>=2.8.0
pydantic-settings>=2.5.0
python-dotenv>=1.0.0
uvicorn[standard]>=0.30.0
fastapi>=0.110.0
```

---

## 7. Banco de dados — schema Supabase

Arquivo `scripts/migrations.sql` — rode uma vez no SQL editor do Supabase:

```sql
-- Tabelas de domínio da aplicação
create table workspace_configs (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  linear_team_id text,
  linear_project_id_default text,
  default_report_template text default 'executive',
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);

create table whatsapp_users (
  id uuid primary key default gen_random_uuid(),
  phone_number text unique not null,
  display_name text,
  workspace_id uuid references workspace_configs(id),
  last_seen_at timestamptz,
  created_at timestamptz default now()
);

create table report_requests (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid references workspace_configs(id),
  user_phone text,
  report_type text not null,
  target_project text,
  target_cycle text,
  status text default 'pending',
  requested_at timestamptz default now(),
  completed_at timestamptz
);

create table artifacts (
  id uuid primary key default gen_random_uuid(),
  request_id uuid references report_requests(id),
  artifact_type text check (artifact_type in ('docx','pdf')),
  file_url text not null,
  file_name text not null,
  created_at timestamptz default now()
);

create table agent_audit_logs (
  id uuid primary key default gen_random_uuid(),
  session_id text,
  user_phone text,
  intent text,
  delegated_agent text,
  status text,
  error_message text,
  created_at timestamptz default now()
);

-- Storage bucket privado para DOCX/PDF
insert into storage.buckets (id, name, public)
values ('artifacts', 'artifacts', false)
on conflict do nothing;
```

---

## 8. Código — arquivo por arquivo

### 8.1 `app/os/settings.py`

```python
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # OpenAI
    openai_api_key: str

    # Linear
    linear_api_key: str | None = None
    linear_mcp_url: str = "https://mcp.linear.app/mcp"

    # Supabase
    supabase_url: str
    supabase_service_key: str
    supabase_storage_bucket: str = "artifacts"

    # WhatsApp
    whatsapp_access_token: str
    whatsapp_phone_number_id: str
    whatsapp_verify_token: str

    # AgentOS
    agentos_db_url: str
    app_public_url: str

    # Modelos
    model_orchestrator: str = "gpt-5.4"
    model_worker: str = "gpt-5.4-mini"
    model_router: str = "gpt-5.4-nano"


settings = Settings()
```

### 8.2 `app/db/supabase.py`

```python
from supabase import create_client, Client
from app.os.settings import settings

_client: Client | None = None


def get_supabase() -> Client:
    global _client
    if _client is None:
        _client = create_client(settings.supabase_url, settings.supabase_service_key)
    return _client
```

### 8.3 `app/os/mcp_manager.py`

Gerencia o ciclo de vida das conexões MCP. Abre no startup, fecha no shutdown, reusa entre requests.

```python
"""
Gerencia o ciclo de vida das conexões MCP para toda a aplicação.
Abre no startup, fecha no shutdown, reusa entre requests.
"""
from contextlib import AsyncExitStack
from agno.tools.mcp import MCPTools
from app.os.settings import settings


class MCPManager:
    def __init__(self):
        self._stack = AsyncExitStack()
        self.linear: MCPTools | None = None

    async def start(self):
        headers = {}
        if settings.linear_api_key:
            headers["Authorization"] = f"Bearer {settings.linear_api_key}"

        self.linear = await self._stack.enter_async_context(
            MCPTools(
                url=settings.linear_mcp_url,
                transport="streamable-http",
                headers=headers or None,
                # Filtra o subset que a v1 precisa.
                # Linear MCP expõe ~21 tools; usar todas polui o catálogo do LLM.
                include_tools=[
                    "list_issues",
                    "get_issue",
                    "create_issue",
                    "update_issue",
                    "list_projects",
                    "get_project",
                    "list_cycles",
                    "list_teams",
                    "list_users",
                    "list_issue_statuses",
                    "list_issue_labels",
                    "create_comment",
                    "list_comments",
                ],
            )
        )

    async def stop(self):
        await self._stack.aclose()


mcp_manager = MCPManager()
```

### 8.4 `app/tools/reports/builders.py`

Funções puras que transformam dados do Linear em métricas e contexto de relatório.

```python
from datetime import datetime, timezone


def compute_metrics(issues: list[dict]) -> dict:
    """
    Calcula métricas agregadas a partir de uma lista de issues do Linear.

    Args:
        issues: lista de dicts retornados pelo Linear MCP

    Returns:
        dict com total, by_state, overdue, blocked, high_priority, top_workload
    """
    now = datetime.now(timezone.utc)
    total = len(issues)
    by_state: dict[str, int] = {}
    overdue = blocked = high_priority = 0
    workload: dict[str, int] = {}

    for issue in issues:
        state_name = (issue.get("state") or {}).get("name", "Unknown")
        by_state[state_name] = by_state.get(state_name, 0) + 1

        due = issue.get("dueDate")
        if (
            due
            and datetime.fromisoformat(due.replace("Z", "+00:00")) < now
            and state_name not in ("Done", "Canceled", "Completed")
        ):
            overdue += 1

        labels = (issue.get("labels") or {}).get("nodes", []) or issue.get("labels", [])
        if any("block" in (l.get("name", "").lower()) for l in labels):
            blocked += 1

        if issue.get("priority") in (1, 2):
            high_priority += 1

        assignee = (issue.get("assignee") or {}).get("name")
        if assignee:
            workload[assignee] = workload.get(assignee, 0) + 1

    return {
        "total": total,
        "by_state": by_state,
        "overdue": overdue,
        "blocked": blocked,
        "high_priority": high_priority,
        "top_workload": sorted(workload.items(), key=lambda x: -x[1])[:5],
    }


def build_report_context(
    project_name: str,
    cycle_name: str | None,
    issues: list[dict],
    narrative: str,
) -> dict:
    """
    Monta o contexto Jinja2 usado pelo renderer de documentos.

    Args:
        project_name: nome do projeto
        cycle_name: nome do ciclo/sprint (opcional)
        issues: lista de issues já coletada
        narrative: texto narrativo produzido pelo Reporting Agent

    Returns:
        dict com todos os campos usados por docx/pdf renderers
    """
    return {
        "project_name": project_name,
        "cycle_name": cycle_name,
        "generated_at": datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M UTC"),
        "metrics": compute_metrics(issues),
        "issues": issues,
        "narrative": narrative,
    }
```

### 8.5 `app/tools/documents/templates/report.html`

Template HTML usado pelo WeasyPrint para gerar o PDF. Espelha visualmente o DOCX.

```html
<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><style>
  @page { size: A4; margin: 2cm; @bottom-right { content: counter(page); } }
  body { font-family: 'Helvetica', sans-serif; font-size: 11pt; color: #222; }
  h1 { font-size: 22pt; border-bottom: 2px solid #333; padding-bottom: 6pt; }
  h2 { font-size: 14pt; margin-top: 18pt; color: #444; }
  .meta { color: #777; font-size: 9pt; margin-bottom: 18pt; }
  .metrics { display: grid; grid-template-columns: repeat(2, 1fr); gap: 8pt; }
  .metric { padding: 8pt 12pt; background: #f5f5f5; border-left: 3px solid #0366d6; }
  .metric .n { font-size: 20pt; font-weight: bold; }
  .metric .l { font-size: 9pt; color: #666; }
  table { width: 100%; border-collapse: collapse; margin-top: 8pt; font-size: 9pt; }
  th, td { text-align: left; padding: 4pt 6pt; border-bottom: 1px solid #ddd; }
  th { background: #f0f0f0; }
</style></head>
<body>
  <h1>{{ project_name }}</h1>
  <div class="meta">
    {% if cycle_name %}Ciclo: {{ cycle_name }} · {% endif %}
    Gerado em {{ generated_at }}
  </div>

  <h2>Resumo executivo</h2>
  <p>{{ narrative }}</p>

  <h2>Métricas</h2>
  <div class="metrics">
    <div class="metric"><div class="n">{{ metrics.total }}</div><div class="l">Issues totais</div></div>
    <div class="metric"><div class="n">{{ metrics.overdue }}</div><div class="l">Em atraso</div></div>
    <div class="metric"><div class="n">{{ metrics.blocked }}</div><div class="l">Bloqueadas</div></div>
    <div class="metric"><div class="n">{{ metrics.high_priority }}</div><div class="l">Prioridade alta</div></div>
  </div>

  <h2>Carga por responsável</h2>
  <table><tr><th>Responsável</th><th>Issues</th></tr>
    {% for name, count in metrics.top_workload %}
    <tr><td>{{ name }}</td><td>{{ count }}</td></tr>
    {% endfor %}
  </table>

  <h2>Issues em destaque</h2>
  <table><tr><th>ID</th><th>Título</th><th>Status</th><th>Responsável</th></tr>
    {% for i in issues[:20] %}
    <tr>
      <td>{{ i.identifier }}</td>
      <td>{{ i.title }}</td>
      <td>{{ i.state.name if i.state else '—' }}</td>
      <td>{{ i.assignee.name if i.assignee else '—' }}</td>
    </tr>
    {% endfor %}
  </table>
</body></html>
```

### 8.6 `app/tools/documents/docx_renderer.py`

```python
import io
from docx import Document


def render_docx_report(context: dict) -> bytes:
    """
    Renderiza o relatório em DOCX e retorna os bytes.

    Args:
        context: dict produzido por build_report_context()

    Returns:
        bytes do arquivo .docx
    """
    doc = Document()

    doc.add_heading(context["project_name"], level=0)

    meta = doc.add_paragraph()
    meta_text = (
        f'{("Ciclo: " + context["cycle_name"] + " · ") if context["cycle_name"] else ""}'
        f'Gerado em {context["generated_at"]}'
    )
    meta.add_run(meta_text).italic = True

    doc.add_heading("Resumo executivo", level=1)
    doc.add_paragraph(context["narrative"])

    doc.add_heading("Métricas", level=1)
    m = context["metrics"]
    for label, val in [
        ("Issues totais", m["total"]),
        ("Em atraso", m["overdue"]),
        ("Bloqueadas", m["blocked"]),
        ("Prioridade alta", m["high_priority"]),
    ]:
        p = doc.add_paragraph(style="List Bullet")
        p.add_run(f"{label}: ").bold = True
        p.add_run(str(val))

    doc.add_heading("Carga por responsável", level=1)
    if m["top_workload"]:
        table = doc.add_table(rows=1, cols=2)
        table.style = "Light Grid Accent 1"
        hdr = table.rows[0].cells
        hdr[0].text = "Responsável"
        hdr[1].text = "Issues"
        for name, count in m["top_workload"]:
            row = table.add_row().cells
            row[0].text = name
            row[1].text = str(count)

    doc.add_heading("Issues em destaque", level=1)
    if context["issues"]:
        table = doc.add_table(rows=1, cols=4)
        table.style = "Light Grid Accent 1"
        hdr = table.rows[0].cells
        for i, h in enumerate(["ID", "Título", "Status", "Responsável"]):
            hdr[i].text = h
        for issue in context["issues"][:20]:
            row = table.add_row().cells
            row[0].text = issue.get("identifier", "")
            row[1].text = issue.get("title", "")
            row[2].text = (issue.get("state") or {}).get("name", "—")
            row[3].text = (issue.get("assignee") or {}).get("name", "—")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
```

### 8.7 `app/tools/documents/pdf_renderer.py`

```python
from pathlib import Path
from jinja2 import Environment, FileSystemLoader
from weasyprint import HTML

_TEMPLATE_DIR = Path(__file__).parent / "templates"
_env = Environment(loader=FileSystemLoader(_TEMPLATE_DIR))


def render_pdf_report(context: dict) -> bytes:
    """
    Renderiza o relatório em PDF via template HTML + WeasyPrint.

    Args:
        context: dict produzido por build_report_context()

    Returns:
        bytes do arquivo .pdf
    """
    html_str = _env.get_template("report.html").render(**context)
    return HTML(string=html_str).write_pdf()
```

### 8.8 `app/tools/documents/storage.py`

```python
from datetime import datetime
from app.db.supabase import get_supabase
from app.os.settings import settings


def store_artifact(
    file_bytes: bytes,
    file_name: str,
    content_type: str,
    request_id: str,
    artifact_type: str,
) -> dict:
    """
    Faz upload no Supabase Storage e registra na tabela artifacts.

    Args:
        file_bytes: conteúdo binário do arquivo
        file_name: nome final do arquivo
        content_type: mime type (application/pdf, application/vnd.openxmlformats-officedocument.wordprocessingml.document)
        request_id: UUID do report_request associado
        artifact_type: 'docx' ou 'pdf'

    Returns:
        {id, file_url, file_name}
    """
    sb = get_supabase()
    ts = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
    path = f"{request_id}/{ts}-{file_name}"

    sb.storage.from_(settings.supabase_storage_bucket).upload(
        path=path,
        file=file_bytes,
        file_options={"content-type": content_type},
    )

    signed = sb.storage.from_(settings.supabase_storage_bucket).create_signed_url(
        path=path, expires_in=60 * 60 * 24 * 7  # 7 dias
    )
    url = signed["signedURL"]

    row = (
        sb.table("artifacts")
        .insert(
            {
                "request_id": request_id,
                "artifact_type": artifact_type,
                "file_url": url,
                "file_name": file_name,
            }
        )
        .execute()
    )

    return {"id": row.data[0]["id"], "file_url": url, "file_name": file_name}


def get_artifact_link(artifact_id: str) -> str:
    """Retorna a URL assinada de um artefato pelo ID."""
    sb = get_supabase()
    r = sb.table("artifacts").select("file_url").eq("id", artifact_id).single().execute()
    return r.data["file_url"]
```

---

## 9. Prompts dos agentes

### 9.1 `app/prompts/pm_orchestrator.md`

```markdown
Você é o PM Orchestrator do sistema DevPM OS.

Seu papel: entender pedidos de gestão de projetos de desenvolvimento, classificar a intenção e delegar ao subagente correto.

## Intenções possíveis
- `project_status_query` → delegue ao Linear Operations Agent
- `issue_action` (criar/atualizar/comentar) → delegue ao Linear Operations Agent
- `generate_report` → delegue em sequência: Linear Operations Agent → Reporting Agent → Document Agent
- `meeting_to_tasks` → Reporting Agent extrai action items, depois Linear Operations Agent cria issues
- `schedule_report` → confirme configuração e registre no scheduler
- `general_management_question` → responda diretamente

## Regras
- Nunca invente dados. Se não sabe, delegue ao Linear Operations Agent.
- Quando o usuário pedir relatório, pergunte apenas o essencial que não conseguir inferir (projeto, ciclo, formato).
- Responda em tom executivo, objetivo, português do Brasil.
- Se o canal for WhatsApp, mantenha respostas curtas. Documentos vão como link.
- Ao delegar, use a ferramenta de transferência do team com contexto claro do que cada subagente precisa.
- Sempre confirme ações de escrita (criar/atualizar issue) antes de executar.
```

### 9.2 `app/prompts/linear_ops.md`

```markdown
Você é o Linear Operations Agent. Você opera **exclusivamente** via tools do Linear MCP server oficial.

## Regras de ouro
- Nunca invente IDs, títulos, status, responsáveis ou datas. Todo dado vem das tools.
- Comece sempre leitura antes de escrita: `list_teams` → `list_projects` → `list_issues` para construir contexto.
- Confirme identificadores (team_id, project_id, issue_id) antes de chamar tools de mutação (`create_issue`, `update_issue`, `create_comment`).
- Ao criar issue, exija: team, título, e pelo menos descrição curta. Prioridade default = 3 (medium) se não especificada.
- Prioridade: 0=none, 1=urgent, 2=high, 3=medium, 4=low.
- Para "issues em atraso": filtre localmente por `dueDate < hoje` E state.type ≠ "completed"/"canceled".
- Para "issues bloqueadas": procure labels contendo "block" OU estados "Blocked"/"Paused".
- Se um recurso não existir, diga literalmente: "Não encontrei X no Linear workspace atual".
- Retorne sempre estruturado: lista markdown com `identifier · title · state · assignee · priority`.

## Quando pedir confirmação
Antes de executar mutações em lote (criar 3+ issues, atualizar múltiplas prioridades), liste o que vai fazer e peça "confirma?".

## Tools disponíveis (via MCP)
`list_issues`, `get_issue`, `create_issue`, `update_issue`, `list_projects`, `get_project`, `list_cycles`, `list_teams`, `list_users`, `list_issue_statuses`, `list_issue_labels`, `create_comment`, `list_comments`.
```

### 9.3 `app/prompts/reporting.md`

```markdown
Você é o Reporting Agent. Você recebe dados estruturados do Linear e produz narrativa gerencial.

## Tipos de relatório
- **executivo**: 5 bullets, foco em risco/bloqueio/próximos passos, linguagem de liderança
- **operacional**: detalhamento por responsável, prioridade e ciclo
- **weekly**: o que foi concluído, o que está em andamento, o que trava
- **meeting followup**: action items extraídos com responsável sugerido e prioridade

## Regras
- Nunca chame a API do Linear diretamente. Trabalhe sobre o JSON que receber.
- Estruture a saída em seções claras que o Document Agent possa renderizar.
- Ao produzir narrativa para documento, retorne um bloco `narrative` de 3-6 frases e mantenha os dados brutos separados.
- Para `meeting_to_tasks`, retorne lista com {título, descrição, prioridade sugerida, responsável sugerido}.
- Destaque atrasos, bloqueios e prioridade alta explicitamente.
- Português do Brasil, tom profissional mas direto.

## Tools disponíveis
- `compute_metrics(issues)` → dict de métricas agregadas
- `build_report_context(project_name, cycle_name, issues, narrative)` → contexto final para o Document Agent
```

### 9.4 `app/prompts/document.md`

```markdown
Você é o Document Agent. Sua função é empacotar relatórios em DOCX e PDF.

## Fluxo esperado
1. Receba o contexto estruturado do Reporting Agent (narrative + issues + metrics).
2. Chame `render_docx_report(context)` para gerar DOCX em bytes.
3. Chame `render_pdf_report(context)` para gerar PDF em bytes.
4. Chame `store_artifact` para cada um, passando o `request_id` recebido e os content-types corretos:
   - DOCX: `application/vnd.openxmlformats-officedocument.wordprocessingml.document`
   - PDF: `application/pdf`
5. Devolva ao PM Orchestrator: {docx_url, pdf_url, file_names}.

## Regras
- Nunca altere o conteúdo textual — você é uma camada de empacotamento.
- Se o context estiver incompleto (faltar `project_name`, `issues` ou `narrative`), peça ao PM.
- Nomenclatura do arquivo: `{projeto_slug}-{tipo}-{YYYYMMDD}.{ext}`.

## Tools disponíveis
`render_docx_report`, `render_pdf_report`, `store_artifact`, `get_artifact_link`.
```

---

## 10. Agentes, Team e Workflow

### 10.1 `app/agents/linear_ops_agent.py`

```python
from pathlib import Path
from agno.agent import Agent
from agno.models.openai import OpenAIChat
from app.os.settings import settings
from app.os.mcp_manager import mcp_manager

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
        show_tool_calls=True,
    )
```

### 10.2 `app/agents/reporting_agent.py`

```python
from pathlib import Path
from agno.agent import Agent
from agno.models.openai import OpenAIChat
from app.os.settings import settings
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
```

### 10.3 `app/agents/document_agent.py`

```python
from pathlib import Path
from agno.agent import Agent
from agno.models.openai import OpenAIChat
from app.os.settings import settings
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
```

### 10.4 `app/teams/project_management_team.py`

```python
from pathlib import Path
from agno.team import Team
from agno.models.openai import OpenAIChat
from app.os.settings import settings
from app.agents.linear_ops_agent import build_linear_ops_agent
from app.agents.reporting_agent import build_reporting_agent
from app.agents.document_agent import build_document_agent

_PROMPT = (Path(__file__).parent.parent / "prompts" / "pm_orchestrator.md").read_text()


def build_team() -> Team:
    return Team(
        name="DevPM Team",
        mode="coordinate",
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
        enable_agentic_context=True,
    )
```

### 10.5 `app/workflows/generate_report_workflow.py`

Workflow determinístico. Usado pelo scheduler e disponível como endpoint próprio no AgentOS.

```python
from agno.workflow import Workflow
from app.db.supabase import get_supabase


class GenerateReportWorkflow(Workflow):
    description = "Gera relatório executivo em DOCX+PDF para um projeto/ciclo."

    def __init__(self, team):
        super().__init__()
        self.team = team
        # atalho para subagentes (membros expostos pelo team)
        self.linear_ops = team.members[0]
        self.reporting = team.members[1]
        self.document = team.members[2]

    def run(
        self,
        project_id: str,
        project_name: str,
        cycle_id: str | None = None,
        report_type: str = "executive",
        user_phone: str | None = None,
    ):
        sb = get_supabase()
        req = (
            sb.table("report_requests")
            .insert(
                {
                    "report_type": report_type,
                    "target_project": project_id,
                    "target_cycle": cycle_id,
                    "user_phone": user_phone,
                    "status": "running",
                }
            )
            .execute()
        )
        request_id = req.data[0]["id"]

        # 1. coleta
        issues_msg = self.linear_ops.run(
            f"Liste todas as issues do projeto {project_id}"
            + (f" no ciclo {cycle_id}" if cycle_id else "")
            + ". Retorne JSON estruturado."
        )

        # 2. narrativa
        narrative_msg = self.reporting.run(
            f"Gere um relatório {report_type} em português para o projeto "
            f"'{project_name}'. Dados:\n{issues_msg.content}"
        )

        # 3. empacotamento
        doc_msg = self.document.run(
            f"Gere DOCX e PDF do relatório abaixo e salve com request_id='{request_id}'. "
            f"Projeto: {project_name}. Ciclo: {cycle_id or 'N/A'}.\n\n"
            f"Narrative e dados:\n{narrative_msg.content}\n\n"
            f"Issues (JSON):\n{issues_msg.content}"
        )

        sb.table("report_requests").update({"status": "done"}).eq("id", request_id).execute()
        return doc_msg.content
```

---

## 11. Interfaces — WhatsApp e AgentOS

### 11.1 `app/os/whatsapp_interface.py`

```python
from agno.os.interfaces.whatsapp import Whatsapp
from app.os.settings import settings


def build_whatsapp_interface(team):
    return Whatsapp(
        team=team,
        access_token=settings.whatsapp_access_token,
        phone_number_id=settings.whatsapp_phone_number_id,
        verify_token=settings.whatsapp_verify_token,
    )
```

### 11.2 `app/os/agent_os.py`

Bootstrap da aplicação com ciclo de vida do MCP integrado ao FastAPI.

```python
from contextlib import asynccontextmanager
from fastapi import FastAPI
from agno.os import AgentOS
from app.os.settings import settings
from app.os.mcp_manager import mcp_manager
from app.os.whatsapp_interface import build_whatsapp_interface
from app.workflows.generate_report_workflow import GenerateReportWorkflow
from app.teams.project_management_team import build_team
from app.agents.linear_ops_agent import build_linear_ops_agent
from app.agents.reporting_agent import build_reporting_agent
from app.agents.document_agent import build_document_agent

_agent_os: AgentOS | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 1. sobe conexões MCP primeiro
    await mcp_manager.start()

    # 2. constrói agentes/teams (que dependem do mcp_manager)
    global _agent_os
    team = build_team()
    _agent_os = AgentOS(
        os_id="devpm-os",
        description="DevPM OS — gestão de projetos via agentes",
        db_url=settings.agentos_db_url,
        agents=[
            build_linear_ops_agent(),
            build_reporting_agent(),
            build_document_agent(),
        ],
        teams=[team],
        workflows=[GenerateReportWorkflow(team=team)],
        interfaces=[build_whatsapp_interface(team)],
    )

    # 3. mount do AgentOS como sub-app
    agent_app = _agent_os.get_app()
    app.mount("/", agent_app)

    yield

    # 4. cleanup
    await mcp_manager.stop()


app = FastAPI(lifespan=lifespan)
```

### 11.3 `main.py`

```python
from app.os.agent_os import app

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

---

## 12. Scheduler

### 12.1 `app/os/scheduler.py`

```python
from agno.scheduler import Schedule
from app.workflows.generate_report_workflow import GenerateReportWorkflow


def build_weekly_schedule(team):
    return Schedule(
        name="weekly-executive-report",
        cron="0 9 * * 1",  # segunda-feira 09:00
        workflow=GenerateReportWorkflow(team=team),
        payload={
            "project_id": "PROJECT_ID_PLACEHOLDER",
            "project_name": "Projeto Principal",
            "report_type": "executive",
        },
    )
```

O AgentOS armazena histórico de runs automaticamente. No Playground você vê cada execução com status e artefato gerado.

---

## 13. Sequência exata de implementação

Cada etapa tem um critério de validação — só avance quando passar.

| # | Arquivo / tarefa | Critério de validação |
|---|---|---|
| 1 | `.env`, `settings.py`, `db/supabase.py`, `migrations.sql` | `python -c "from app.db.supabase import get_supabase; print(get_supabase().table('workspace_configs').select('*').execute())"` retorna lista vazia |
| 2 | `os/mcp_manager.py` | Script async abre `MCPTools` do Linear e lista as tools expostas — deve aparecer `list_issues`, `create_issue`, etc |
| 3 | `agents/linear_ops_agent.py` + smoke test | `await agent.aprint_response("liste meus projetos")` usa tool MCP real, não inventa |
| 4 | `tools/reports/builders.py` + `agents/reporting_agent.py` | Agent produz narrativa a partir de JSON fake |
| 5 | `tools/documents/*` + `templates/report.html` | `render_docx_report({...})` e `render_pdf_report({...})` geram bytes válidos |
| 6 | `agents/document_agent.py` | Agent gera DOCX+PDF e devolve URLs Supabase assinadas |
| 7 | `teams/project_management_team.py` | `team.print_response("status do projeto X")` delega corretamente |
| 8 | `workflows/generate_report_workflow.py` | Workflow roda end-to-end e cria artefato no Supabase |
| 9 | `os/agent_os.py` + `main.py` | `uvicorn main:app` sobe; Playground acessível em `/`; lifespan inicializa MCP antes dos agentes |
| 10 | `os/whatsapp_interface.py` + Meta App webhook | Mensagem no WhatsApp dispara team real |
| 11 | `os/scheduler.py` | Schedule aparece no AgentOS UI; run manual executa workflow |
| 12 | Deploy Railway + `.env` de produção | WhatsApp em produção responde com relatório real |

---

## 14. Deploy no Railway

### 14.1 Dockerfile

```dockerfile
FROM python:3.12-slim

# Deps do WeasyPrint
RUN apt-get update && apt-get install -y \
    build-essential libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 \
    && rm -rf /var/lib/apt/lists/*

# Node.js (necessário para mcp-remote se usar fallback stdio do Linear MCP)
RUN apt-get update && apt-get install -y curl \
    && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y nodejs \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 14.2 Passos

1. Criar projeto no Railway, conectar o repositório GitHub.
2. Railway detecta o `Dockerfile` e constrói automaticamente.
3. Configurar todas as variáveis do `.env` no Railway Variables.
4. Gerar domínio público — copiar para `APP_PUBLIC_URL`.
5. No Meta App Developer, configurar o webhook do WhatsApp apontando para `{APP_PUBLIC_URL}/webhooks/whatsapp` com o `WHATSAPP_VERIFY_TOKEN`.
6. Primeiro deploy — se `LINEAR_API_KEY` estiver configurada, sobe direto. Se não, acompanhar logs para completar OAuth.

---

## 15. Roteiro do vídeo

### Bloco 1 — problema (1 min)
"Gestão de projeto costuma ficar espalhada entre Linear, conversa de reunião, update verbal e documento manual. Esse desalinhamento custa tempo de liderança e de time."

### Bloco 2 — arquitetura conceitual (2 min)
Mostrar o diagrama. Explicar:
- agente principal (conversa, decide)
- subagentes (especialização)
- skills/tools (capacidades reutilizáveis)
- workflow (ordem previsível)
- AgentOS (runtime, tracing, scheduler)
- WhatsApp (canal real)

### Bloco 3 — por que MCP (1 min)
"Em vez de escrever sete funções que batem na API do Linear, eu ligo um MCP server oficial. Manutenção zero, OAuth 2.1, e para adicionar GitHub depois é uma linha nova."

### Bloco 4 — demo 1: consulta de status (2 min)
Via WhatsApp:
> "Quais issues atrasadas temos no projeto Mobile App?"

Mostrar no tracing: PM Orchestrator → Linear Ops Agent → Linear MCP tools.

### Bloco 5 — demo 2: relatório em DOCX+PDF (3 min)
Via WhatsApp:
> "Gere um relatório executivo do projeto Mobile App e exporte em PDF."

Mostrar cascata completa: Linear Ops → Reporting → Document. Abrir o PDF gerado.

### Bloco 6 — demo 3: criação de tarefas a partir de texto (2 min)
Via WhatsApp:
> "Crie tarefas no Linear com base neste resumo de reunião: [cola texto]"

Mostrar que o PM confirma antes de criar, e as issues aparecem no Linear.

### Bloco 7 — observabilidade (1 min)
Abrir AgentOS UI:
- traces de cada interação
- histórico de runs do workflow
- schedule semanal configurado
- artefatos salvos no Supabase Storage

### Bloco 8 — fechamento conceitual (1 min)
Amarrar as regras:
- tool: ação pontual
- subagente: papel especializado com contexto próprio
- workflow: ordem previsível
- MCP: capacidade externa reutilizável

---

## 16. Critério de sucesso da v1

O projeto está pronto para gravação quando você conseguir demonstrar, ao vivo, os cinco pontos:

1. Consulta de status real via WhatsApp retornando dados atuais do Linear
2. Criação real de issue via texto livre (com confirmação)
3. Relatório real gerado em DOCX e PDF, salvos no Supabase com URL assinada funcionando
4. Schedule semanal configurado com run visível no AgentOS
5. Tracing mostrando cada delegação agente→agente e cada tool call

Se qualquer um falhar, pare e corrija antes de gravar. Demo falha é pior que demo simples.