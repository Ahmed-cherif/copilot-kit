-- Sentinel operational schema.
-- Idempotent enough for a local database; migrations should be versioned in production.

create table if not exists requests (
    id                uuid primary key default gen_random_uuid(),
    tenant_id         text        not null,
    requester_id      text        not null,
    client_request_id text        not null,
    text              text        not null,
    slots             jsonb       not null default '{}'::jsonb,
    status            text        not null default 'received',
    created_at        timestamptz not null default now(),
    unique (tenant_id, client_request_id)
);
create index if not exists requests_tenant_created_idx on requests (tenant_id, created_at desc);
create index if not exists requests_status_idx on requests (tenant_id, status);

create table if not exists validations (
    id             uuid primary key default gen_random_uuid(),
    request_id     uuid references requests (id) on delete cascade,
    decision       text        not null,
    completeness   real        not null,
    reasons        jsonb       not null default '[]'::jsonb,
    missing        jsonb       not null default '[]'::jsonb,
    bundle_version text,
    created_at     timestamptz not null default now()
);

create table if not exists clarifications (
    id          uuid primary key default gen_random_uuid(),
    request_id  uuid references requests (id) on delete cascade,
    round       int         not null,
    question    text        not null,
    answer      text,
    state       text        not null default 'awaiting_user',
    expires_at  timestamptz,
    created_at  timestamptz not null default now()
);
create index if not exists clarifications_request_idx on clarifications (request_id, round);

create table if not exists executions (
    id            uuid primary key default gen_random_uuid(),
    request_id    uuid references requests (id) on delete cascade,
    thread_id     text        not null,
    status        text        not null default 'queued',
    plan          jsonb       not null default '[]'::jsonb,
    budget_usd    numeric(10,4) not null default 5,
    spent_usd     numeric(10,4) not null default 0,
    deadline_at   timestamptz,
    started_at    timestamptz,
    finished_at   timestamptz,
    created_at    timestamptz not null default now()
);
create index if not exists executions_request_idx on executions (request_id);
create index if not exists executions_status_idx on executions (status, created_at desc);

create table if not exists agent_runs (
    id           uuid primary key default gen_random_uuid(),
    execution_id uuid references executions (id) on delete cascade,
    agent        text        not null,
    branch       text,
    status       text        not null default 'running',
    input_tokens integer     not null default 0,
    output_tokens integer    not null default 0,
    cost_usd     numeric(10,6) not null default 0,
    error        text,
    started_at   timestamptz not null default now(),
    finished_at  timestamptz
);
create index if not exists agent_runs_execution_idx on agent_runs (execution_id, agent);

create table if not exists tool_calls (
    id           uuid primary key default gen_random_uuid(),
    execution_id uuid references executions (id) on delete cascade,
    tool         text        not null,
    server_id    text,
    allowed      boolean     not null,
    reason       text,
    duration_ms  int,
    created_at   timestamptz not null default now()
);
create index if not exists tool_calls_execution_idx on tool_calls (execution_id);

create table if not exists policy_decisions (
    id             uuid primary key default gen_random_uuid(),
    point          text        not null,
    tenant_id      text,
    actor          text,
    allow          boolean     not null,
    reason         text        not null,
    bundle_version text,
    input_hash     text,
    created_at     timestamptz not null default now()
);
create index if not exists policy_decisions_point_idx on policy_decisions (point, created_at desc);

create table if not exists usage_ledger (
    id                uuid primary key default gen_random_uuid(),
    execution_id      uuid references executions (id) on delete cascade,
    request_id        uuid,
    agent             text,
    model_provider    text,
    model_name        text,
    input_tokens      integer     not null default 0,
    output_tokens     integer     not null default 0,
    cached_tokens     integer     not null default 0,
    estimated_cost    numeric(12,6) not null default 0,
    pricing_version   text,
    co2e_g            numeric(12,6) not null default 0,
    co2_method_version text,
    created_at        timestamptz not null default now()
);
create index if not exists usage_ledger_execution_idx on usage_ledger (execution_id);
create index if not exists usage_ledger_created_idx on usage_ledger (created_at desc);

create table if not exists events (
    id           bigserial primary key,
    execution_id uuid not null,
    sequence     int  not null,
    event_type   text not null,
    node_id      text,
    data         jsonb not null default '{}'::jsonb,
    created_at   timestamptz not null default now(),
    unique (execution_id, sequence)
);

create table if not exists kpi_daily (
    day          date not null,
    tenant_id    text not null,
    requests     int  not null default 0,
    accepted     int  not null default 0,
    completed    int  not null default 0,
    escalations  int  not null default 0,
    tokens       bigint not null default 0,
    cost_usd     numeric(14,6) not null default 0,
    co2e_g       numeric(14,6) not null default 0,
    primary key (day, tenant_id)
);

create table if not exists admin_actions (
    id         uuid primary key default gen_random_uuid(),
    actor_id   text not null,
    intent     text not null,
    target_id  uuid,
    payload    jsonb not null default '{}'::jsonb,
    confirmed  boolean not null default false,
    created_at timestamptz not null default now()
);
