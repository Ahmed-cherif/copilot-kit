# Six decision points for one domain. Fail closed: unknown input or missing bundle = deny.
#   opa test policy/<id> --coverage      (gate: >= 90 %)
#   opa eval -d policy/<id> -i input.json 'data.travelops.authz.decision'
package travelops.authz

import future.keywords.in
import future.keywords.if
import future.keywords.every

default decision := {"allow": false, "reason": "no_policy_match"}

# ---------------------------------------------------------------- 1. intake.accept
intake_ok if {
    input.action == "intake.accept"
    input.args.cost_centre              # a request without an owner cannot be accepted
    input.actor.tenant == input.tenant
}

# ---------------------------------------------------------------- 2. tool.invoke
tool_ok if {
    input.action == "tool.invoke"
    input.tool in data.tools[input.tenant].allowed
    level_ok
    amount_ok
}

level_ok if {
    not input.tool in data.tools[input.tenant].destructive
} else if {
    input.actor.role in {"admin", "service"}
}

amount_ok if {
    input.args.amount_ms == 0
} else if {
    input.args.amount_ms <= data.limits[input.tenant][input.actor.role].max_single_tool_ms
}

# ---------------------------------------------------------------- 3. agent.spawn
spawn_ok if {
    input.action == "agent.spawn"
    input.agent in data.agents[input.tenant].enabled
}

# ---------------------------------------------------------------- 4. approval.route
route := {"allow": true, "chain": chain} if {
    input.action == "approval.route"
    amount := input.args.estimated_cost_ms
    chain := concat_chain(amount)
}

concat_chain(amount) := c if {
    c := array.concat(
        ["manager"],
        array.concat(
            cond(amount > 10000000, ["finance"]),                     # 10 000 in minor units
            cond(amount > 60000000, ["security"])))                   # 60 000
}

cond(ok, xs) := xs if ok
cond(ok, _) := [] if not ok

# ---------------------------------------------------------------- 5. dossier.export
export_ok if {
    input.action == "dossier.export"
    input.args.evidence_complete == true                             # no export with degraded branches
}

# ---------------------------------------------------------------- 6. admin.query
query_ok if {
    input.action == "admin.query"
    input.actor.role in {"admin", "auditor"}
    input.args.tables_allowlisted == true
    input.args.single_statement == true
}

# ---------------------------------------------------------------- dispatch
decision := {"allow": true, "reason": "ok"} if intake_ok
decision := {"allow": true, "reason": "ok"} if tool_ok
decision := {"allow": true, "reason": "ok"} if spawn_ok
decision := route                         if input.action == "approval.route"
decision := {"allow": true, "reason": "ok"} if export_ok
decision := {"allow": true, "reason": "ok"} if query_ok
