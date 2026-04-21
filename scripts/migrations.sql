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
