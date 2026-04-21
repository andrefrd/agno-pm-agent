## DevPM OS — Blueprint técnico completo

### Stack final

| Camada | Tecnologia |
|---|---|
| Framework de agentes | Agno SDK |
| Runtime + interfaces | AgentOS |
| Deploy | Railway (template oficial AgentOS) |
| Banco de dados | Supabase Postgres |
| Fonte operacional | Linear (GraphQL API) |
| Canais de entrada | AgentOS Playground · WhatsApp · HTTP webhook |
| Agendamento | AgentOS Scheduler (cron nativo) |
| Observabilidade | AgentOS Tracing |
| Geração de documentos | python-docx + WeasyPrint |

---

### Estrutura de pastas

```
devpm-os/
├── agents/
│   ├── project_manager.py     # agente principal
│   ├── linear_ops.py          # subagente Linear
│   ├── reporting.py           # subagente de relatórios
│   └── document.py            # subagente de documentos
├── skills/
│   ├── linear_skill.py        # Linear API client + tools
│   ├── doc_skill.py           # geração DOCX
│   └── pdf_skill.py           # conversão e extração PDF
├── teams/
│   └── devpm_team.py          # Agno Team unindo os subagentes
├── workflows/
│   └── report_workflow.py     # workflow de relatório executivo
├── scheduler/
│   └── weekly_report.py       # cron de relatório semanal
├── db/
│   └── supabase_client.py     # conexão Supabase Postgres
├── config/
│   └── settings.py            # env vars, Linear token, etc.
├── agentos.yaml               # configuração AgentOS
└── requirements.txt
```

---

### Agente principal — `project_manager.py`

Responsabilidades: receber a mensagem do usuário (vinda do Playground, WhatsApp ou webhook), entender a intenção, decidir qual subagente ou workflow acionar, consolidar e devolver a resposta final. Ele é o único ponto de contato externo com o sistema.

Configuração básica:

```python
from agno.agent import Agent
from teams.devpm_team import devpm_team

project_manager = Agent(
    name="Project Manager Agent",
    description="Orquestra o time DevPM OS",
    team=devpm_team,
    instructions=[
        "Identifique a intenção do usuário.",
        "Para operações no Linear, delegue ao Linear Ops Agent.",
        "Para relatórios, delegue ao Reporting Agent.",
        "Para geração de documentos ou PDFs, delegue ao Document Agent.",
        "Consolide a resposta antes de devolver ao usuário.",
    ],
    markdown=True,
)
```

---

### Team — `devpm_team.py`

```python
from agno.team import Team
from agents.linear_ops import linear_ops_agent
from agents.reporting import reporting_agent
from agents.document import document_agent

devpm_team = Team(
    name="DevPM Team",
    agents=[linear_ops_agent, reporting_agent, document_agent],
    mode="coordinate",   # PM decide quem acionar
)
```

---

### Subagentes

**Linear Ops Agent** — acessa a API GraphQL do Linear. Tools: `list_issues`, `get_issue`, `create_issue`, `update_issue`, `list_projects`, `list_cycles`, `add_comment`. Responde perguntas como "quais tarefas estão atrasadas no ciclo atual" ou cria issues a partir de uma lista de itens de ação.

**Reporting Agent** — consome dados estruturados vindos do Linear Ops Agent e produz sumários executivos, operacionais e semanais. Não faz chamadas diretas ao Linear — recebe o JSON já processado e transforma em narrativa.

**Document Agent** — transforma a saída do Reporting Agent em arquivos. Usa a Doc Skill para gerar o DOCX e a PDF Skill para converter. Devolve o caminho/URL do artefato gerado.

---

### Skills

**Linear Skill** — wrapper em torno da API GraphQL do Linear. Expõe cada operação como uma tool discreta que os agentes podem chamar diretamente.

**Doc Skill** — usa `python-docx` para montar documentos com hierarquia tipográfica definida: título do documento, seção, parágrafo, tabela de itens. Garante output consistente independente do agente que chama.

**PDF Skill** — usa `WeasyPrint` para converter o DOCX ou HTML gerado pela Doc Skill em PDF. Oferece também extração de texto de PDFs existentes e preview de páginas quando necessário.

---

### Scheduler — relatório semanal automático

```python
# scheduler/weekly_report.py
from agno.scheduler import Scheduler

scheduler = Scheduler()

@scheduler.cron("0 9 * * 1")   # toda segunda às 09h
def weekly_devpm_report():
    result = project_manager.run(
        "Gere o weekly report do time com base no Linear da última semana."
    )
    # salva no Supabase e envia via WhatsApp ou Playground
```

O AgentOS armazena o histórico de execuções automaticamente, então você consegue mostrar no vídeo a lista de runs passadas com status e artefato gerado.

---

### WhatsApp

O AgentOS já tem a interface de WhatsApp como feature nativa. A configuração vai em `agentos.yaml`:

```yaml
interfaces:
  - type: whatsapp
    agent: project_manager
  - type: playground
    agent: project_manager
```

Não é necessário nenhum middleware extra — o AgentOS gerencia o webhook do WhatsApp Business API e roteia para o agente principal.

---

### Banco — Supabase Postgres

Tabelas necessárias:

| Tabela | Uso |
|---|---|
| `agent_runs` | histórico de execuções (gerado pelo AgentOS) |
| `artifacts` | referências de DOCX e PDF gerados |
| `scheduler_logs` | registro dos cron jobs |
| `linear_cache` | cache opcional de dados do Linear |

Railway tem o template `agentos-railway` com Postgres já embutido, mas a substituição por Supabase é direta — só trocar a `DATABASE_URL`.

---

### Fluxo do cenário principal (vídeo)

```
Usuário via WhatsApp:
  "Me dê um relatório executivo do projeto Backend Q2."
          ↓
Project Manager Agent
  → identifica: relatório executivo
  → aciona Linear Ops Agent
          ↓
Linear Ops Agent
  → list_issues (filtro: projeto Backend Q2)
  → list_cycles (ciclo ativo)
  → devolve JSON estruturado
          ↓
Reporting Agent
  → recebe JSON
  → produz sumário executivo (atrasos, bloqueios, próximos passos)
          ↓
Document Agent
  → Doc Skill → gera DOCX
  → PDF Skill → converte para PDF
  → armazena URL no Supabase
          ↓
Project Manager Agent
  → consolida resposta
  → devolve ao usuário: sumário + link do PDF
```

---

Segue o blueprint completo, já ajustado para:

* **Agno + AgentOS**
* **WhatsApp**
* **Railway**
* **Supabase**
* **sem Trigger.dev**

A documentação atual do Agno sustenta esse desenho: o AgentOS pode ser implantado no Railway com domínio público e PostgreSQL; a interface de WhatsApp permite expor **agents, teams ou workflows** que lidam com texto, imagem, vídeo, áudio e documentos; Teams servem para coordenação multiagente; e o Scheduler já existe no AgentOS para cron jobs e histórico de execução. ([Agno][1])

# 1. Objetivo do projeto

Construir um **Agente de Gestão de Projetos de Desenvolvimento** que opere via WhatsApp e seja capaz de:

* consultar dados do Linear;
* responder perguntas de gestão;
* gerar relatórios executivos e operacionais;
* criar ou atualizar tarefas no Linear;
* gerar artefatos em **DOCX** e **PDF**;
* rodar relatórios agendados.

A ideia é que ele seja um exemplo minimamente real para liderança técnica e gestão de times, e ao mesmo tempo sirva como peça didática para explicar:

* agente principal;
* subagentes;
* skills/tools;
* teams;
* workflows;
* scheduler;
* observabilidade.

# 2. Tese arquitetural do vídeo

A linha central do vídeo deve ser esta:

> “O agente principal conversa e decide.
> Os subagentes especializam.
> As skills executam capacidades.
> O AgentOS dá runtime, tracing e scheduler.
> O WhatsApp vira o canal real de operação.”

Isso fica coerente com o papel de Teams no Agno, em que um líder delega para membros conforme seus papéis, e com o papel do Scheduler para disparar endpoints do AgentOS com cron e histórico de execução. ([Agno][2])

# 3. Escopo funcional da v1

A v1 deve cobrir 4 capacidades principais.

## 3.1 Consulta operacional do projeto

Exemplos:

* “Quais issues estão atrasadas no projeto X?”
* “Qual o status do ciclo atual?”
* “Quais tickets estão bloqueados?”
* “Quem está com mais itens em aberto?”

## 3.2 Ação operacional no Linear

Exemplos:

* “Crie uma issue para corrigir o bug Y”
* “Atualize a prioridade dessa issue”
* “Comente nessa tarefa com o resumo da reunião”

## 3.3 Geração de relatório

Exemplos:

* “Gere um relatório executivo do projeto X”
* “Me dê um status report semanal do time backend”
* “Transforme isso em DOCX e PDF”

## 3.4 Relatórios agendados

Exemplos:

* toda segunda às 9h;
* todo dia útil às 18h;
* relatório do ciclo atual.

O Scheduler do AgentOS já cobre criação de cron jobs, execução de endpoints e histórico de runs. ([Agno][3])

# 4. Arquitetura lógica

## 4.1 Componentes

### Canal

* **WhatsApp Business API** via Meta App + webhooks no AgentOS. A interface oficial do Agno já prevê esse setup. ([Agno][1])

### Runtime

* **AgentOS** rodando no Railway. O template oficial sobe AgentOS com PostgreSQL e domínio público. ([Agno][4])

### Banco

* **Supabase Postgres** para persistência principal:

  * usuários/sessões complementares;
  * cache de relatórios;
  * metadados dos artefatos;
  * mapeamentos de projeto/equipe;
  * auditoria própria do app.

### Fonte externa

* **Linear API**

### Artefatos

* geração de **DOCX**
* geração de **PDF**

## 4.2 Agentes

### Agente principal

**PM Orchestrator Agent**

Responsabilidades:

* entender o pedido;
* identificar intenção;
* escolher subagente;
* consolidar resposta;
* decidir quando gerar documento;
* decidir quando consultar dados ou quando agir.

### Subagente 1

**Linear Operations Agent**

Responsabilidades:

* consultar issues, ciclos, projetos, equipes;
* criar/update/comentar tickets;
* responder perguntas estruturadas sobre execução.

### Subagente 2

**Reporting Agent**

Responsabilidades:

* transformar dados do Linear em visão gerencial;
* montar status report, resumo semanal, bloqueios, riscos, próximos passos;
* produzir saída textual estruturada.

### Subagente 3

**Document Agent**

Responsabilidades:

* gerar DOCX;
* gerar PDF;
* empacotar relatório final;
* devolver links ou anexos.

O Agno suporta times de agentes com líder delegando por papel, inclusive com modos de coordenação específicos. ([Agno][2])

# 5. Skills e tools

Aqui eu faria uma distinção prática:

* **skill** = pacote de comportamento + instruções + capacidades relacionadas
* **tool** = função operacional concreta

## 5.1 Skill Linear

Capacidades:

* listar issues;
* obter issue;
* listar projetos;
* listar ciclos;
* criar issue;
* atualizar issue;
* comentar em issue;
* buscar tickets por filtro.

Tools sugeridas:

* `linear_list_issues`
* `linear_get_issue`
* `linear_create_issue`
* `linear_update_issue`
* `linear_comment_issue`
* `linear_list_cycles`
* `linear_list_projects`

## 5.2 Skill Report

Capacidades:

* gerar relatório executivo;
* gerar relatório operacional;
* gerar resumo de sprint;
* gerar follow-up de reunião;
* gerar weekly report.

Tools sugeridas:

* `build_executive_report`
* `build_operational_report`
* `build_weekly_report`
* `build_meeting_followup`

## 5.3 Skill Document

Capacidades:

* renderizar relatório em DOCX;
* converter para PDF;
* salvar artefato;
* devolver URL ou anexo.

Tools sugeridas:

* `render_docx_report`
* `render_pdf_report`
* `store_artifact`
* `get_artifact_link`

# 6. Regra arquitetural: quando usar tool, subagente e workflow

Esse ponto precisa ficar explícito no vídeo.

## Use tool quando:

* a ação é pontual;
* a fronteira é clara;
* não precisa de identidade própria;
* não precisa de janela de contexto separada.

Ex.: listar issues, criar PDF, salvar artefato.

## Use subagente quando:

* existe um papel especializado;
* vale separar contexto;
* o raciocínio é diferente do orquestrador;
* há risco de poluir o agente principal com detalhes.

Ex.: análise do estado do projeto, criação de relatório, documentação.

## Use workflow quando:

* a ordem dos passos importa mais que a autonomia;
* existe sequência previsível;
* a operação é quase determinística.

Ex.: coletar dados → sintetizar → renderizar docx → converter pdf → salvar.

No Agno, Teams e Workflows existem como conceitos próprios, então você consegue ilustrar exatamente essa separação. ([Agno][2])

# 7. Fluxos principais

## 7.1 Fluxo A — consulta de status

Mensagem:

> “Me dê um panorama do projeto Mobile App”

Passos:

1. WhatsApp recebe mensagem.
2. AgentOS cria/recupera sessão.
3. PM Orchestrator classifica a intenção como `project_status_query`.
4. Delegação para Linear Operations Agent.
5. Linear Agent coleta:

   * projeto;
   * ciclo atual;
   * issues abertas;
   * issues em atraso;
   * bloqueadas;
   * prioridade alta.
6. Reporting Agent sintetiza.
7. PM Orchestrator devolve resposta no WhatsApp.

## 7.2 Fluxo B — relatório executivo em DOCX/PDF

Mensagem:

> “Gere um relatório executivo do projeto X e exporte em PDF”

Passos:

1. PM Orchestrator entende intenção `generate_report`.
2. Linear Operations Agent coleta dados.
3. Reporting Agent gera estrutura:

   * resumo executivo;
   * evolução;
   * riscos;
   * bloqueios;
   * próximos passos.
4. Document Agent:

   * renderiza DOCX;
   * converte para PDF;
   * salva metadados no Supabase.
5. AgentOS responde com resumo + links/artefatos.

## 7.3 Fluxo C — criação de tarefas a partir de texto

Mensagem:

> “Crie tarefas no Linear a partir deste resumo de reunião”

Passos:

1. PM Orchestrator detecta `meeting_to_tasks`.
2. Reporting Agent extrai action items.
3. Linear Operations Agent cria issues.
4. PM Orchestrator responde com:

   * títulos criados;
   * responsáveis sugeridos;
   * prioridades sugeridas.

## 7.4 Fluxo D — relatório agendado

Ação:

* schedule diário/semanal

Passos:

1. Schedule criado no AgentOS para endpoint do agente.
2. Poller executa no cron configurado.
3. Agent gera relatório.
4. Pode salvar artefato e opcionalmente enviar por WhatsApp a um número administrativo.

O Scheduler do AgentOS executa endpoints do AgentOS por cron, com retries e run history. ([Agno][3])

# 8. Modelo de dados no Supabase

Mesmo com AgentOS tendo persistência própria, eu manteria um esquema de domínio no Supabase.

## Tabelas

### `workspace_configs`

Campos:

* `id`
* `name`
* `linear_team_id`
* `linear_project_id_default`
* `default_report_template`
* `created_at`
* `updated_at`

### `whatsapp_users`

Campos:

* `id`
* `phone_number`
* `display_name`
* `workspace_id`
* `last_seen_at`
* `created_at`

### `report_requests`

Campos:

* `id`
* `workspace_id`
* `user_phone`
* `report_type`
* `target_project`
* `target_cycle`
* `status`
* `requested_at`
* `completed_at`

### `artifacts`

Campos:

* `id`
* `request_id`
* `artifact_type` (`docx`, `pdf`)
* `file_url`
* `file_name`
* `created_at`

### `agent_audit_logs`

Campos:

* `id`
* `session_id`
* `user_phone`
* `intent`
* `delegated_agent`
* `status`
* `error_message`
* `created_at`

### `meeting_ingestions`

Campos:

* `id`
* `source_type`
* `raw_text`
* `normalized_text`
* `workspace_id`
* `created_at`

# 9. Estrutura de pastas sugerida

```text
devpm-os/
  app/
    agents/
      pm_orchestrator.py
      linear_ops_agent.py
      reporting_agent.py
      document_agent.py
    teams/
      project_management_team.py
    workflows/
      generate_report_workflow.py
      meeting_to_tasks_workflow.py
    tools/
      linear/
        client.py
        issues.py
        projects.py
        cycles.py
      reports/
        builders.py
        templates.py
      documents/
        docx_renderer.py
        pdf_renderer.py
        storage.py
      whatsapp/
        notifications.py
    db/
      supabase.py
      repositories/
        artifacts_repo.py
        reports_repo.py
        audit_repo.py
    prompts/
      pm_orchestrator.md
      linear_ops.md
      reporting.md
      document.md
    schemas/
      intents.py
      reports.py
      linear.py
    os/
      agent_os.py
      scheduler.py
      settings.py
  tests/
  scripts/
    seed_workspace.py
    local_run.py
  .env.example
  requirements.txt
  README.md
```

# 10. Endpoints e superfícies do sistema

## 10.1 AgentOS

Você expõe agentes/teams/workflows no AgentOS.

Sugestão:

* `/agents/pm-orchestrator/runs`
* `/teams/project-management/runs`
* `/workflows/generate-report/runs`

## 10.2 Scheduler

Criar schedules para:

* weekly report
* daily blocker digest
* cycle closing snapshot

A doc do Scheduler mostra exatamente esse modelo de endpoint path e payload. ([Agno][3])

## 10.3 WhatsApp

A interface do WhatsApp no Agno já trata webhook handling, parâmetros e tipos de mídia. ([Agno][1])

# 11. Prompting de cada agente

## 11.1 PM Orchestrator

Objetivo:

* classificar intenção;
* decidir delegação;
* pedir esclarecimento só quando estritamente necessário;
* responder de forma executiva.

Intenções-base:

* `project_status_query`
* `issue_action`
* `generate_report`
* `meeting_to_tasks`
* `schedule_report`
* `general_management_question`

## 11.2 Linear Operations Agent

Objetivo:

* trabalhar de forma factual;
* não inventar dados;
* retornar resultados estruturados;
* sempre indicar quando não encontrou projeto/ciclo/issue.

## 11.3 Reporting Agent

Objetivo:

* sintetizar dados em formato útil à gestão;
* destacar risco, bloqueio, atraso e próximos passos;
* separar visão executiva e visão operacional.

## 11.4 Document Agent

Objetivo:

* transformar estrutura textual em documento final;
* manter padrão visual;
* gerar nome de arquivo consistente;
* devolver metadados do artefato.

# 12. Workflow principal de relatório

Mesmo sem Trigger.dev, eu usaria um workflow interno no Agno para o caso de relatório.

## Etapas

1. validar input;
2. resolver projeto/ciclo/time;
3. coletar dados do Linear;
4. calcular métricas;
5. gerar narrativa;
6. renderizar DOCX;
7. converter PDF;
8. salvar artefatos;
9. responder ao usuário.

Isso deixa claro no vídeo que:

* nem tudo precisa ser “um agente”;
* workflow é ótimo quando a sequência é previsível.

# 13. Métricas que o relatório deve trazer

Para ficar “real world”, eu incluiria:

* total de issues abertas;
* issues concluídas no ciclo;
* issues em atraso;
* issues bloqueadas;
* issues de prioridade alta;
* throughput do ciclo;
* responsáveis com maior carga;
* principais riscos;
* próximos passos;
* resumo executivo em 5 bullets.

# 14. Deploy e operação

## Railway

A doc oficial do Agno para Railway já traz AgentOS + PostgreSQL + domínio público. Você vai adaptar esse template para apontar o domínio e variáveis do seu ambiente. ([Agno][4])

## Banco

Você quer Supabase como banco de domínio. Sem problema. A parte mais limpa é:

* deixar o AgentOS funcionar com sua própria persistência conforme a template/base;
* usar Supabase para o que é dado do seu app e artefatos.

## Secrets

Você precisará, no mínimo:

* `OPENAI_API_KEY`
* `LINEAR_API_KEY`
* credenciais do Supabase
* credenciais/segredos do Meta App/WhatsApp
* URLs públicas corretas para webhooks

A interface de WhatsApp depende do setup de Meta App, WhatsApp Business API e webhooks. ([Agno][1])

# 15. Ordem de implementação

Eu seguiria exatamente nesta ordem.

## Fase 1 — núcleo local

1. subir projeto Agno local;
2. criar PM Orchestrator;
3. criar Linear Operations Agent;
4. conectar Linear;
5. provar queries básicas;
6. criar Reporting Agent;
7. provar geração textual de relatório.

## Fase 2 — documentos

8. criar Document Agent;
9. gerar DOCX;
10. gerar PDF;
11. persistir artefatos no Supabase.

## Fase 3 — team/workflow

12. montar Team de gestão;
13. criar workflow de relatório;
14. mostrar tracing.

## Fase 4 — WhatsApp

15. configurar Meta App;
16. conectar WhatsApp interface;
17. expor número;
18. provar:

* status query
* geração de relatório
* criação de issue por texto

## Fase 5 — scheduler

19. ativar scheduler no AgentOS;
20. criar relatório semanal;
21. validar run history.

# 16. Roteiro do vídeo

## Bloco 1 — problema

“Gestão de projeto está espalhada entre Linear, conversa e documento manual.”

## Bloco 2 — arquitetura

Explicar:

* agente principal;
* subagentes;
* skills;
* workflow;
* WhatsApp;
* AgentOS;
* Supabase;
* Railway.

## Bloco 3 — demo 1

Pergunta via WhatsApp:
“Quais issues atrasadas temos no projeto X?”

## Bloco 4 — demo 2

Via WhatsApp:
“Gere um relatório executivo e exporte em PDF.”

## Bloco 5 — demo 3

Via WhatsApp:
“Crie tarefas no Linear com base neste resumo.”

## Bloco 6 — observabilidade

Mostrar:

* traces;
* runs;
* scheduler;
* artefatos.

## Bloco 7 — fechamento conceitual

Amarrar:

* quando usar agente;
* quando usar skill/tool;
* quando usar subagente;
* quando usar workflow.

# 17. Critério de sucesso da v1

O projeto está bom para gravação quando você conseguir demonstrar, ao vivo:

1. uma consulta de status real no WhatsApp;
2. uma criação real de issue no Linear;
3. um relatório real gerado em DOCX e PDF;
4. um agendamento real de report;
5. tracing visível no AgentOS.

# 18. Minha recomendação final de escopo

Para não virar um projeto infinito, a v1 do vídeo deve ficar limitada a:

* **1 agente principal**
* **3 subagentes**
* **3 skills**
* **1 workflow de relatório**
* **1 schedule semanal**
* **1 canal: WhatsApp**
* **1 fonte externa: Linear**

Esse recorte já cobre praticamente todos os pontos conceituais da reunião, mas ainda é implementável.

No próximo passo, eu posso transformar este blueprint em algo imediatamente executável: **o plano técnico de implementação por arquivo**, com os prompts iniciais de cada agente, as tools mínimas e a sequência exata de código.

[1]: https://docs.agno.com/agent-os/interfaces/whatsapp/introduction?utm_source=chatgpt.com "WhatsApp - Agno"
[2]: https://docs.agno.com/teams/overview?utm_source=chatgpt.com "What are Teams? - Agno"
[3]: https://docs.agno.com/scheduler/overview?utm_source=chatgpt.com "Scheduler - Agno - docs.agno.com"
[4]: https://docs.agno.com/production/templates/railway?utm_source=chatgpt.com "AgentOS on Railway - Agno"


### Ordem de implementação (para o vídeo seguir)

1. Setup Railway + Supabase + AgentOS
2. Linear Skill (conexão + tools básicas)
3. Linear Ops Agent funcionando isolado
4. Reporting Agent consumindo saída do Linear Ops
5. Doc Skill + PDF Skill
6. Document Agent orquestrando as skills
7. Agno Team unindo os três subagentes
8. Project Manager Agent como orquestrador
9. Testes dos três cenários principais
10. Scheduler com cron semanal
11. Ativar interface WhatsApp no `agentos.yaml`
12. Demonstrar Tracing no AgentOS
