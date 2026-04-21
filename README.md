# 🤖 DevPM OS — Agente de Gestão de Projetos

> Agente multiagente de gestão de projetos de desenvolvimento, construído com **Agno SDK**, conectado ao **Linear** via MCP, com geração de relatórios em DOCX/PDF e deploy no **Railway**.

## ✨ Funcionalidades

- **Consulta operacional** — Pergunte sobre issues, ciclos, bloqueios e carga do time diretamente ao agente
- **Ações no Linear** — Crie issues, atualize prioridades e comente em tarefas via linguagem natural
- **Relatórios executivos** — Geração automática de relatórios em DOCX e PDF com métricas reais do projeto
- **Relatórios agendados** — Scheduler integrado para reports diários/semanais via cron
- **WhatsApp** *(planejado)* — Interface conversacional via WhatsApp Business API

## 🏗️ Arquitetura

```
Usuário (WhatsApp / Playground / HTTP)
        ↓
  PM Orchestrator Agent (coordena)
        ↓
  ┌─────────────────────┬──────────────────┬─────────────────────┐
  │ Linear Ops Agent    │ Reporting Agent  │ Document Agent      │
  │ (consulta/ação      │ (narrativa e     │ (DOCX, PDF,         │
  │  via MCP)           │  métricas)       │  armazenamento)     │
  └─────────────────────┴──────────────────┴─────────────────────┘
        ↓                      ↓                     ↓
   Linear API            OpenAI GPT           Supabase Storage
```

## 🛠️ Stack

| Camada | Tecnologia |
|---|---|
| Framework de agentes | [Agno SDK](https://github.com/agno-agi/agno) |
| Runtime | AgentOS (FastAPI) |
| Deploy | Railway |
| Banco de dados | Supabase Postgres |
| Fonte operacional | Linear (MCP Server) |
| Geração de documentos | python-docx + WeasyPrint |

## 📂 Estrutura do Projeto

```
agno-pm-agent/
├── app/
│   ├── agents/            # Agentes especialistas
│   │   ├── linear_ops_agent.py
│   │   ├── reporting_agent.py
│   │   └── document_agent.py
│   ├── core/              # Settings e MCP Manager
│   ├── db/                # Supabase client
│   ├── prompts/           # System prompts dos agentes
│   ├── teams/             # Team (coordenação multiagente)
│   ├── tools/             # Tools de relatórios e documentos
│   └── workflows/         # Workflows orquestrados
├── scripts/               # Migrations e scripts de teste
├── main.py                # Entrypoint FastAPI
├── Dockerfile
├── requirements.txt
└── .env.example
```

## 🚀 Quick Start

### Pré-requisitos

Veja a lista completa em [`Requisitos.md`](Requisitos.md).

### Setup

```bash
# Clone o repositório
git clone https://github.com/andrefrd/agno-pm-agent.git
cd agno-pm-agent

# Crie o ambiente virtual
python3 -m venv .venv
source .venv/bin/activate

# Instale dependências
pip install -r requirements.txt

# Configure variáveis de ambiente
cp .env.example .env
# Edite .env com suas chaves (OpenAI, Linear, Supabase)

# Rode as migrations no Supabase SQL Editor
# (conteúdo em scripts/migrations.sql)

# Inicie o servidor
uvicorn main:app --host 0.0.0.0 --port 8000
```

### Teste rápido

```bash
curl http://localhost:8000/health
```

## 📖 Documentação Base

Este projeto foi especificado e planejado através dos seguintes documentos:

| Documento | Descrição |
|---|---|
| [`Blueprint.md`](Blueprint.md) | Blueprint técnico completo — arquitetura, agentes, skills, workflows e modelo de dados |
| [`Plano_de_implantacao.md`](Plano_de_implantacao.md) | Plano de implementação detalhado com 12 etapas técnicas |
| [`Requisitos.md`](Requisitos.md) | Checklist de pré-requisitos e configurações necessárias |

## 🤖 Criado com IA

Este projeto foi integralmente desenvolvido com o auxílio de um agente de IA (**Antigravity** — agente de coding avançado do Google DeepMind).

O processo completo de criação — desde a concepção da arquitetura, passando pela implementação das sprints, testes e validações — está documentado em:

📄 **[`Histórico.md`](Histórico.md)** — Transcrição completa da conversa de desenvolvimento com o agente de IA

O histórico demonstra o fluxo real de trabalho com um agente de coding:
- Planejamento e quebra em sprints (Product Manager Agent — *John*)
- Decisões arquiteturais (Architect Agent — *Winston*)
- Implementação e debugging (Developer Agent — *Amelia*)
- Validação e testes automatizados
- Party Mode — orquestração multiagente para desenvolvimento colaborativo

## 📄 Licença

MIT
