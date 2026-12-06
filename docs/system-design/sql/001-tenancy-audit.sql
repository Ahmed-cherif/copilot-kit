-- 001 — tenancy, identity, cost centres, audit chain, RLS and the queues' indexes.
-- Idempotent: safe to run twice. Complements examples/sentinel-app/sql/schema.sql (11 operational tables).
--   psql "$DATABASE_URL" -f docs/system-design/sql/001-tenancy-audit.sql

create extension if not exists pgcrypto;

-- ---------------------------------------------------------------- tenancy
create table if not exists tenants (
    id            text primary key,
    name          text not null,
    region        text not null default 'eu-south-1',
    plan          text not null default 'business',
    quotas        jsonb not null default '{"requests_per_min": 60, "dossiers_per_day": 5000}'::jsonb,
    retention     jsonb not null default '{"requests_days": 730, "events_days": 30, "ledger_days": 1095}'::jsonb,
    created_at    timestamptz not null default now()
);

create table if not exists users (
    id            text primary key,               -- IdP subject, never a local password
    tenant_id     text not null references tenants (id) on delete cascade,
    email         text not null,
    display_name  text,
    role          text not null default 'requester'
                  check (role in ('requester','manager','finance','desk','admin','auditor','partner')),
    grade         text not null default 'G3',
    cost_centre   text,
    passport_cc   text,                            -- last two chars only, or a hash in stricter tenancies
    active        boolean not null default true,
    created_at    timestamptz not null default now(),
    unique (tenant_id, email)
);
create index if not exists users_tenant_role_idx on users (tenant_id, role) where active;

create table if not exists cost_centres (
    id            text primary key,
    tenant_id     text not null references tenants (id) on delete cascade,
    label         text not null,
    active        boolean not null default true,
    budget_year   numeric(14,2),
    spent_year    numeric(14,2) not null default 0
);

-- ---------------------------------------------------------------- delegation (bounded by mandate)
create table if not exists delegations (
    id            uuid primary key default gen_random_uuid(),
    tenant_id     text not null references tenants (id) on delete cascade,
    from_user     text not null references users (id),
    to_user       text not null references users (id),
    max_amount    numeric(14,2),
    domain        text,
    starts_at     timestamptz not null default now(),
    expires_at    timestamptz not null,
    check (expires_at > starts_at)
);
create index if not exists delegations_active_idx on delegations (tenant_id, to_user, expires_at);

-- ---------------------------------------------------------------- audit hash chain
create table if not exists audit_chain (
    id            bigserial primary key,
    tenant_id     text not null,
    entity        text not null,                  -- 'decision' | 'approval' | 'export'
    entity_id     text not null,
    payload_hash  text not null,
    prev_hash     text,
    entry_hash    text not null,
    created_at    timestamptz not null default now()
);
create index if not exists audit_chain_tenant_idx on audit_chain (tenant_id, created_at desc);
-- append-only: no update, no delete
revoke update, delete on audit_chain from public;

-- ---------------------------------------------------------------- outbox for reliable async work
create table if not exists outbox (
    id            bigserial primary key,
    tenant_id     text not null,
    topic         text not null,                  -- 'request.accepted' | 'approval.decided' | …
    payload       jsonb not null,
    attempts      int not null default 0,
    available_at  timestamptz not null default now(),
    claimed_at    timestamptz,
    done_at       timestamptz
);
create index if not exists outbox_due_idx on outbox (available_at) where done_at is null;

-- ---------------------------------------------------------------- row-level security
do $$
declare t text;
begin
  foreach t in array array['requests','validations','executions','agent_runs','tool_calls',
                           'policy_decisions','approvals','documents','events','usage_ledger',
                           'users','cost_centres','delegations','audit_chain','outbox']
  loop
    execute format('alter table if exists %I enable row level security', t);
    execute format('drop policy if exists %I on %I', t || '_tenant', t);
    execute format($p$
      create policy %I on %I
      using (tenant_id = current_setting('app.tenant_id', true))
      with check (tenant_id = current_setting('app.tenant_id', true))
    $p$, t || '_tenant', t);
  end loop;
end $$;

-- ---------------------------------------------------------------- monthly partitions (example: requests)
-- Apply to requests, validations, executions, agent_runs, tool_calls, usage_ledger, events.
create table if not exists requests_2027_02 partition of requests
    for values from ('2027-02-01') to ('2027-03-01');

-- ---------------------------------------------------------------- operational views for the admin screens
create or replace view kpi_queue_age as
select tenant_id,
       count(*) filter (where status = 'needs_input') as needs_input,
       count(*) filter (where status = 'escalated')   as escalated,
       max(date_part('epoch', now() - created_at))::int as oldest_age_s
from requests
group by tenant_id;

create or replace view kpi_cost_per_day as
select tenant_id, date_trunc('day', created_at) as day,
       sum(estimated_cost)::numeric(14,2) as usd,
       sum(co2e_g)::numeric(14,2) as co2e_g
from usage_ledger
group by tenant_id, day;
