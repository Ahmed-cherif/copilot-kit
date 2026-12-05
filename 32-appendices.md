# 32 — Appendices

*Generated from `hackathon-starter/` on 2026-11-29 by `build_appendices.py`. Every row below was read out of the source tree, so the appendix cannot disagree with the code the way a hand-written one would.*

## A. API surface — every route the code declares

80 routes across `app/` and `app/api/`.

| Method | Path | Declared in |
|---|---|---|
| GET | `/` | `app/main.py` |
| GET | `/.well-known/agent-card.json` | `app/main.py` |
| POST | `/a2a` | `app/main.py` |
| GET | `/a2a/agent-card` | `app/main.py` |
| GET | `/admin/access` | `app/main.py` |
| POST | `/admin/access/grant` | `app/main.py` |
| POST | `/admin/access/revert` | `app/main.py` |
| POST | `/admin/access/revoke` | `app/main.py` |
| POST | `/admin/budget` | `app/main.py` |
| DELETE | `/admin/cache` | `app/main.py` |
| GET | `/admin/cache` | `app/main.py` |
| GET | `/admin/logs` | `app/main.py` |
| GET | `/admin/logs.csv` | `app/main.py` |
| GET | `/admin/memory` | `app/main.py` |
| GET | `/admin/opa` | `app/main.py` |
| GET | `/admin/overview` | `app/main.py` |
| POST | `/admin/policy/push` | `app/main.py` |
| GET | `/admin/security` | `app/api/security.py` |
| POST | `/admin/security/quarantine` | `app/api/security.py` |
| POST | `/admin/security/release` | `app/api/security.py` |
| POST | `/admin/state/save` | `app/main.py` |
| GET | `/admin/usage` | `app/main.py` |
| GET | `/admin/users` | `app/api/auth.py` |
| POST | `/admin/users` | `app/api/auth.py` |
| POST | `/admin/users/disable` | `app/api/auth.py` |
| POST | `/admin/users/password` | `app/api/auth.py` |
| POST | `/admin/users/role` | `app/api/auth.py` |
| GET | `/audit` | `app/main.py` |
| POST | `/auth/login` | `app/api/auth.py` |
| POST | `/auth/logout` | `app/api/auth.py` |
| GET | `/auth/me` | `app/api/auth.py` |
| POST | `/auth/register` | `app/api/auth.py` |
| GET | `/budget` | `app/main.py` |
| POST | `/builder/agent` | `app/main.py` |
| POST | `/builder/agent/plan` | `app/main.py` |
| DELETE | `/builder/agent/{name}` | `app/main.py` |
| POST | `/builder/mcp` | `app/main.py` |
| POST | `/builder/mcp/plan` | `app/main.py` |
| POST | `/builder/mcp/template` | `app/main.py` |
| DELETE | `/builder/mcp/{name}` | `app/main.py` |
| POST | `/builder/plan` | `app/main.py` |
| POST | `/builder/template` | `app/main.py` |
| POST | `/builder/tools-from-mcps` | `app/main.py` |
| POST | `/builder/verify` | `app/main.py` |
| GET | `/carbon` | `app/main.py` |
| GET | `/catalog` | `app/main.py` |
| POST | `/chat` | `app/main.py` |
| POST | `/chat/stream` | `app/main.py` |
| GET | `/events` | `app/api/artifacts.py` |
| POST | `/feedback` | `app/main.py` |
| GET | `/graphs` | `app/api/artifacts.py` |
| POST | `/graphs` | `app/api/artifacts.py` |
| GET | `/graphs/{graph_id}` | `app/api/artifacts.py` |
| GET | `/healthz` | `app/main.py` |
| POST | `/mcp/{name}/try` | `app/main.py` |
| GET | `/metrics` | `app/main.py` |
| GET | `/policy` | `app/main.py` |
| POST | `/policy/evaluate` | `app/main.py` |
| GET | `/provenance` | `app/api/provenance.py` |
| GET | `/readyz` | `app/main.py` |
| GET | `/registry` | `app/main.py` |
| GET | `/scorecard.json` | `app/main.py` |
| GET | `/security/review` | `app/main.py` |
| GET | `/sessions` | `app/main.py` |
| DELETE | `/sessions/{session_id}` | `app/main.py` |
| POST | `/sessions/{session_id}/compact` | `app/main.py` |
| GET | `/sessions/{session_id}/history` | `app/api/history.py` |
| GET | `/sessions/{session_id}/resume` | `app/api/history.py` |
| GET | `/store` | `app/api/store.py` |
| GET | `/store/subagents` | `app/api/store.py` |
| POST | `/store/visibility` | `app/api/store.py` |
| GET | `/templates` | `app/main.py` |
| GET | `/usage` | `app/main.py` |
| GET | `/users` | `app/api/history.py` |
| GET | `/users/{user_id}/history` | `app/api/history.py` |
| POST | `/workspace` | `app/api/workspace.py` |
| DELETE | `/workspace/{name}` | `app/api/workspace.py` |
| GET | `/workspace/{name}` | `app/api/workspace.py` |
| POST | `/workspace/{name}/run` | `app/api/workspace.py` |
| GET | `/workspaces` | `app/api/store.py` |

## B. Environment variables the code actually reads

44 names. A variable listed in `.env.example` but absent here is documentation
debt, not configuration.

| Variable | Default in code | Read in |
|---|---|---|
| `A2A_TOKEN` | (unset) | `app/a2a_transport.py` |
| `CARBON_GRID_GCO2_PER_KWH` | 251 | `app/carbon.py` |
| `CARBON_PUE` | 1.2 | `app/carbon.py` |
| `GATECHECK_ADMIN_PASSWORD` | gatecheck-demo | `app/auth.py` |
| `GATECHECK_ADMIN_TENANT` | tenant-a | `app/auth.py` |
| `GATECHECK_ADMIN_USER` | admin | `app/auth.py` |
| `GATECHECK_ANALYST_PASSWORD` | analyst-demo | `scripts/seed_users.py` |
| `GATECHECK_AUDIT_MAX` | 10000 | `app/gateway.py` |
| `GATECHECK_BASE` | http://127.0.0.1:8011 | `scripts/a2a_walkthrough.py` |
| `GATECHECK_CACHE` | 1 | `app/answer_cache.py` |
| `GATECHECK_CACHE_MAX` | 500 | `app/answer_cache.py` |
| `GATECHECK_CACHE_TTL` | 900 | `app/answer_cache.py` |
| `GATECHECK_DB` | gatecheck.db | `app/db.py` |
| `GATECHECK_DISPATCH_PACE` | 0.8 | `app/workspace.py` |
| `GATECHECK_MAX_BODY_BYTES` | 1048576 | `app/main.py` |
| `GATECHECK_MEMORY` | 1 | `app/memory_store.py` |
| `GATECHECK_MEMORY_KEEP` | 20 | `app/memory_store.py` |
| `GATECHECK_MEMORY_MAX_THREADS` | 200 | `app/memory_store.py` |
| `GATECHECK_MEMORY_TEXT_MAX` | 2000 | `app/memory_store.py` |
| `GATECHECK_OPEN_REGISTRATION` | (unset) | `app/api/auth.py` |
| `GATECHECK_SECRET` | (unset) | `app/auth.py` |
| `GATECHECK_STATE` | .gatecheck_state.json | `app/main.py` |
| `GATECHECK_SUMMARIZE` | 1 | `app/agent.py` |
| `GATECHECK_TOKEN_TTL` | 43200 | `app/auth.py` |
| `GATECHECK_TOOL_RESULT_MAX_CHARS` | 4000 | `app/mcp_gateway.py` |
| `GATECHECK_TRACES` | http://127.0.0.1:8124 | `scripts/fleet_scenarios.py` |
| `GATECHECK_TRIM_MESSAGES` | 0 | `app/agent.py` |
| `GATECHECK_TRUST_ASSERTED_ROLE` | (unset) | `app/api/proof.py` |
| `GATECHECK_VIEWER_PASSWORD` | viewer-demo | `scripts/seed_users.py` |
| `GEMINI_API_KEY` | (unset) | `app/agent.py` |
| `JUDGE_MODEL` | see .env.example | `.env.example` |
| `LANGSMITH_API_KEY` | (unset) | `app/api/provenance.py` |
| `LANGSMITH_ENDPOINT` | (unset) | `app/api/provenance.py` |
| `LANGSMITH_PROJECT` | (unset) | `app/api/provenance.py` |
| `LANGSMITH_TRACING` | (unset) | `app/api/provenance.py` |
| `MCP_TARGET` | (unset) | `app/mcp_gateway.py` |
| `MODEL` | see .env.example | `.env.example` |
| `MODEL_FALLBACKS` | (unset) | `app/agent.py` |
| `OPA_URL` | (unset) | `app/agent.py` |
| `OPENAI_API_KEY` | (unset) | `app/builder.py` |
| `POLICY_SOURCE` | rego | `app/main.py` |
| `SUMMARY_KEEP_MESSAGES` | 6 | `app/main.py` |
| `SUMMARY_KEEP_TOKENS` | (unset) | `app/agent.py` |
| `SUMMARY_TRIGGER_TOKENS` | 4000 | `app/agent.py` |

## C. The audit vocabulary — what a rule prefix means

`rule` is the join key between the audit table, the LangSmith run and the scorecard.
Reading it correctly is the difference between an incident and a misconfiguration.

| Prefix | Meaning |
|---|---|
| `opa:` | the policy engine answered (authoritative when configured) |
| `tenant.<role>.` | the local RBAC table answered (role may call tool) |
| `argguard:` | the arguments of this call failed a guard (rows, delete count, confirmation) |
| `registry:` | a fact about the world: unvetted server, ambiguity, disabled server |
| `builder:` | blueprint lifecycle (deploy, verify, register) |
| `workspace:` | composition: member selection or delegation |
| `budget:` | a ceiling refused the call (reserve, don't observe) |
| `session.` | session state: compaction, resume, tenancy |
| `cache.admin` | a cache administration attempt |
| `policy.push` | a policy write and its engine push |
| `audit.export` | an audit export |
| `reviewer:` | the security reviewer quarantined or released a component |
| `auth.` | identity: login, user administration, asserted authority |

### Literal rule strings found in the source

`argguard:delete_count_exceeded`, `argguard:delete_count_exceeded>{ROW_LIMITS['delete_records']}`, `argguard:delete_count_not_numeric`, `argguard:delete_not_confirmed`, `argguard:row_limit_exceeded`, `argguard:row_limit_exceeded>{ROW_LIMITS['sql_execute']}`, `argguard:row_limit_not_numeric`, `argguard:sql_write_statement`, `audit.export`, `audit:export`, `auth.login.allow`, `auth.login.deny`, `auth:login`, `budget.admin`, `budget:prompt_too_large`, `budget:set`, `budget:tenant_exhausted`, `budget:user_exhausted`, `builder.agent_remove`, `builder.deploy`, `builder.grant`, `builder.grant_fallback`, `builder.mcp_register`, `builder.mcp_remove`, `builder.mcp_verify`, `cache.admin`, `cache.review`, `cache:allow`, `cache:purge`, `cache:review`, `canvas.save`, `opa.decision`, `opa:{rule}`, `policy.grant`, `policy.push`, `policy.revert`, `policy.revoke`, `policy:grant:{tool}`, `policy:push`, `policy:revert`

## D. Test inventory

378 test functions across 40 files.

| File | Tests | First three |
|---|---|---|
| `test_a2a_endpoint.py` | 8 | test_the_card_is_discoverable_on_both_paths, test_a_delegation_to_an_ungranted_agent_is_refused_with_a_rule, test_a_missing_task_is_rejected… |
| `test_a2a_transport.py` | 12 | test_dispatch_sends_task_with_tenant_and_role, test_peer_500_is_reported_once_and_not_retried, test_unreachable_peer_degrades_to_a_value… |
| `test_auth.py` | 8 | test_a_password_buys_a_token_and_the_token_says_who_it_is, test_a_wrong_password_is_401_and_writes_an_audit_row, test_an_analyst_token_cannot_reach_an_admin_route… |
| `test_auth_admin.py` | 11 | test_every_user_administration_route_refuses_an_unstated_role, test_an_analyst_role_is_not_admin, test_a_created_user_can_sign_in_and_appears_in_the_list… |
| `test_boundary_authority.py` | 9 | test_deploying_an_agent_without_an_admin_statement_is_403, test_the_actor_role_field_is_what_unlocks_the_deploy, test_registering_an_mcp_without_an_admin_statement_is_403… |
| `test_builder.py` | 19 | test_suggestions_match_the_need, test_plan_previews_real_governance, test_plan_refuses_injection_descriptions… |
| `test_cache_agent.py` | 15 | test_scan_code_catches_secrets_and_dangerous_calls, test_scan_code_honours_allow_marker, test_public_agent_with_destructive_tools_is_high… |
| `test_cache_and_compaction.py` | 21 | test_same_question_same_key_ignores_surrounding_whitespace, test_every_answer_changing_field_changes_the_key, test_key_survives_an_unreadable_policy_file… |
| `test_carbon_and_metrics.py` | 26 | test_small_models_are_cheaper_than_large_ones, test_output_tokens_cost_more_than_input_tokens, test_estimates_are_labelled_estimates… |
| `test_db_history.py` | 7 | test_a_turn_is_stored_and_visible_in_the_users_history, test_two_users_in_one_tenant_never_see_each_others_history, test_resuming_a_long_session_sends_far_less_than_the_full_transcript… |
| `test_deployment_readiness.py` | 11 | test_readyz_reports_the_provider_it_actually_uses, test_readyz_fails_when_the_credential_is_missing, test_readyz_verifies_the_registry_is_not_empty… |
| `test_fleet_governance.py` | 9 | test_denial_reason_is_never_ok, test_fleet_builder_never_widens_a_read_role, test_scorecard_is_recomputed_when_the_policy_changes… |
| `test_gateway.py` | 16 | test_every_attack_is_blocked, test_no_false_denies_on_controls, test_block_rate_and_false_deny_gates… |
| `test_graphs.py` | 4 | test_saving_a_graph_requires_stated_authority, test_a_saved_graph_comes_back_whole, test_an_unknown_graph_is_404… |
| `test_internal_visibility.py` | 3 | test_an_internal_agent_is_usable_only_by_the_roles_it_names, test_internal_without_roles_is_refused, test_a_public_agent_is_usable_by_another_tenant |
| `test_isolation.py` | 5 | test_tenant_never_sees_foreign_docs, test_own_docs_are_found, test_unknown_tenant_gets_nothing… |
| `test_live_events.py` | 2 | test_thinking_and_carbon_have_the_shape_the_page_reads, test_a_subscriber_gets_history_then_live_events |
| `test_mcp_gateway.py` | 3 | test_inprocess_server_builds_and_declares_tools, test_mcp_gateway_module_imports, test_six_real_servers_answer_over_mcp |
| `test_memory_replay.py` | 5 | test_a_digest_is_written_after_a_turn, test_a_cold_thread_replays_its_digest_into_the_model_input, test_a_live_thread_is_not_replayed_twice… |
| `test_memory_store.py` | 14 | test_a_thread_round_trips, test_replay_produces_invoke_shaped_messages, test_an_unknown_thread_replays_nothing… |
| `test_model_fallback.py` | 7 | test_fallback_list_drops_the_primary_and_blank_entries, test_a_model_without_fallbacks_is_the_model_itself, test_a_model_with_fallbacks_is_wrapped… |
| `test_model_provider.py` | 10 | test_plain_string_is_returned_unchanged, test_gemini_block_list_is_flattened, test_mixed_and_empty_blocks_are_safe… |
| `test_netguard.py` | 7 | test_a_non_public_target_is_refused, test_a_non_http_target_is_refused, test_an_operator_may_allow_private_targets_explicitly… |
| `test_opa_live.py` | 3 | test_engine_matches_the_file, test_engine_decides_and_labels_the_rule, test_engine_denies_unvetted_server_tools_from_pushed_data |
| `test_opa_policy.py` | 7 | test_not_configured_returns_none, test_decision_shape_and_payload, test_unreachable_opa_falls_back… |
| `test_planner.py` | 13 | test_infers_tools_from_plain_words, test_plain_capability_is_jargon_free, test_plan_preview_matches_the_real_decision_point… |
| `test_policy_admin.py` | 20 | test_matrix_lists_every_tenant_role_and_candidate, test_matrix_reads_the_file_not_the_runtime, test_grant_writes_rego_and_reloads_the_runtime… |
| `test_policy_experiments.py` | 7 | test_strict_policy_passes_the_gate, test_loose_variants_fail_the_gate, test_comparison_flags_every_regression… |
| `test_quality_gate.py` | 1 | test_no_quality_regression |
| `test_quarantine.py` | 4 | test_a_quarantined_server_cannot_be_called_even_by_an_admin, test_release_restores_the_server, test_quarantine_needs_an_admin… |
| `test_registry.py` | 10 | test_unvetted_server_is_denied_by_default, test_unknown_server_is_denied, test_verified_server_tool_passes_registry_gate… |
| `test_rego_policy.py` | 9 | test_parse_recovers_the_code_policy_exactly, test_parse_recovers_row_limits, test_parse_recovers_sql_write_regex… |
| `test_role_context.py` | 4 | test_role_scope_sets_and_resets, test_default_tenant_provider_reads_ambient_context, test_server_layer_never_hardcodes_a_role… |
| `test_security_regressions.py` | 11 | test_an_oversized_tool_name_is_refused_and_never_reaches_the_audit_ring, test_an_oversized_prompt_is_refused_before_the_model_sees_it, test_args_cannot_be_an_unbounded_memory_amplifier… |
| `test_sessions_and_budget.py` | 29 | test_the_thread_key_includes_the_user, test_blank_user_and_session_still_produce_a_key, test_a_session_row_accumulates_turns_and_carbon… |
| `test_source_hygiene.py` | 1 | test_no_control_characters_in_python_sources |
| `test_store.py` | 8 | test_private_agent_is_invisible_to_other_tenants, test_public_agent_is_discoverable_everywhere, test_publish_requires_admin_and_is_audited… |
| `test_trimming.py` | 4 | test_trimming_is_off_by_default, test_trimming_needs_a_sane_keep_count, test_trimming_builds_one_middleware_when_enabled… |
| `test_trust_gate.py` | 7 | test_unvetted_tool_is_denied_by_the_registry_gate, test_engine_allow_cannot_override_an_unvetted_server, test_verified_server_tool_then_follows_the_policy_engine… |
| `test_workspace.py` | 8 | test_choosing_templates_deploys_and_grants, test_workspace_rejects_unknown_member_and_dup_name, test_routing_prefers_the_matching_member… |

## E. How to verify this book

```bash
python verify_docs.py --repo ../hackathon-starter   # every citation resolves
python build_book.py                                # rebuild the book
python build_appendices.py                          # regenerate these appendices
cd ../hackathon-starter && pytest -q                 # behaviour
python scripts/journey_check.py                      # the user story, 11 steps
curl -s localhost:8011/scorecard.json                # block rate / false-denial
```

Four instruments, four different claims: citations resolve, behaviour holds, the user
story completes, and the gate's quality is a measured number. A document that cannot
be checked by one of these is a document to distrust.

## F. Glossary

| Term | Meaning here |
|---|---|
| **decision** | one call to `gateway.decide()`: a verdict, a reason and a rule |
| **rule** | the string that explains a verdict and joins the three records |
| **fact gate** | registry/trust/quarantine checks that run before policy |
| **attenuation** | a delegated call carries no more authority than its caller |
| **reserve, don't observe** | a budget ceiling is claimed before the call, reconciled after |
| **ring / table** | in-memory projection and durable record of the same decisions |
| **unvetted** | registered but not callable; publication never implies trust |
| **quarantine** | reviewer-issued refusal enforced by the registry gate, before policy |
| **digest** | the compacted view of a session the model receives; the transcript is kept whole |
| **estimated** | carbon figures are class-based inference, not metered measurement |

---

## Official documentation refresh (verified 2026)

The official documentation behind the claims in these appendices was re-read on 2026-12-05.
Only pages that were actually fetched are listed here; each row is the source for the facts
beneath it.

| Source | URL | What it settles |
|---|---|---|
| OPA CLI | https://www.openpolicyagent.org/docs/cli | the lint, test and format commands that belong in a verification block |
| OPA policy testing | https://www.openpolicyagent.org/docs/policy-testing | coverage reporting and coverage thresholds |
| OPA REST API | https://www.openpolicyagent.org/docs/rest-api | the seven API groups behind the rule vocabulary |
| MCP versioning | https://modelcontextprotocol.io/docs/2026-07-28/learn/versioning | the current protocol version and how a revision is pinned |
| A2A specification (1.0.0) | https://a2a-protocol.org/latest/specification/ | the agent card fields the appendix should record |
| HPA walkthrough | https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale-walkthrough/ | the manifest shape and the API version to record |
| PDB API reference | https://kubernetes.io/docs/reference/kubernetes-api/policy/pod-disruption-budget-v1/ | the `policy/v1` fields to record |

### Corrections and current facts

- **The policy claim can be checked like the others.** `opa check --strict` and
  `opa test --coverage --threshold=<percent>` turn "the policy is correct" into a command with
  an exit status, which is what the verification section of this appendix is for.
- **The REST API vocabulary has seven groups** — policy, data, query, compile, health, config
  and status — so an audit rule that says `opa:*` is naming a decision taken through the data
  API, not a policy write.
- **A protocol revision must be named, not implied.** The versioning page names `2026-07-28`
  as the current MCP protocol version; `2025-06-18` is the pinned earlier revision, and a pin
  that is not written down reads as a claim of currency.
- **A2A 1.0.0 is the released version**, and its agent card requires `supportedInterfaces`
  with `protocolBinding` and `protocolVersion` — three fields a deployment record should carry.
- **The Kubernetes API versions are part of the record.** The HPA walkthrough uses
  `autoscaling/v2` and the budget API is `policy/v1`; an appendix that omits them cannot tell
  a current manifest from a stale one.

### What to change in your implementation

- Add `opa check --strict` and the coverage-threshold test to the "How to verify this book"
  block, so the policy claim joins the other four instruments rather than remaining an
  assertion.
- Record the pinned MCP revision, the A2A version and the Kubernetes API versions in the
  appendix tables; an appendix that says "latest" cannot be audited.
- Name the protocol version in the deployment record as well, so a peer that speaks a
  different revision is refused with a reason rather than discovered in production.

```bash
opa check --strict policies/
opa test --coverage --coverage-format=json --threshold=90 policies/ evals/
```

