# Sentinel policy pack.
# Four decision points, one contract, default deny everywhere.
#
#   opa check --strict policy/
#   opa test policy/ --verbose
#   opa test policy/ --coverage --threshold=90

package sentinel.intake
import rego.v1

default allow := false
default reason := "no_rule_matched"

required := {"goal", "data_sources", "success_criteria", "budget_usd", "deadline"}
max_budget := 25

allow if {
	input.action == "intake.accept"
	input.actor.tenant == input.resource.tenant
	every field in required {
		object.get(input.args, field, null) != null
	}
	input.args.budget_usd <= max_budget
}

reason := "missing_required" if {
	some field in required
	object.get(input.args, field, null) == null
}

reason := "budget_exceeded" if {
	input.args.budget_usd > max_budget
}

reason := "tenant_scope" if {
	input.actor.tenant != input.resource.tenant
}

obligations := {"redact_pii": true} if {
	object.get(input.args, "sensitivity", "") == "confidential"
}

---

package sentinel.mcp
import rego.v1

default allow := false
default reason := "no_rule_matched"

role_tools := {
	"analyst": {"search_corpus", "web_search", "run_sql", "make_chart", "policy_check", "classify_data"},
	"admin": {"search_corpus", "web_search", "run_sql", "make_chart", "policy_check", "classify_data", "send_email", "issue_refund"},
}

allow if {
	input.action == "mcp.execute"
	input.actor.tenant == input.resource.tenant
	input.resource.tool in role_tools[input.actor.role]
}

reason := "tenant_scope" if {
	input.actor.tenant != input.resource.tenant
}

reason := "role_capability" if {
	not input.resource.tool in role_tools[input.actor.role]
}

reason := "destructive_requires_approval" if {
	input.resource.tool in {"send_email", "issue_refund"}
	input.context.approved != true
}

---

package sentinel.sql
import rego.v1

default allow := false
default reason := "no_rule_matched"

allow if {
	input.action == "sql.execute"
	input.actor.tenant == input.tenant
	lower(input.args.sql) contains "select"
	not lower(input.args.sql) contains "insert"
	not lower(input.args.sql) contains "update"
	not lower(input.args.sql) contains "delete"
	not lower(input.args.sql) contains "drop"
	input.args.sql contains "tenant_id"
}

reason := "not_select" if {
	not lower(input.args.sql) contains "select"
}

reason := "write_attempt" if {
	some verb in {"insert", "update", "delete", "drop", "truncate"}
	lower(input.args.sql) contains verb
}

reason := "missing_tenant_predicate" if {
	not input.args.sql contains "tenant_id"
}

---

package sentinel.admin
import rego.v1

default allow := false
default reason := "no_rule_matched"

admin_actions := {"approve", "reject", "change_validation_scope", "assign"}

allow if {
	input.action == "admin.action"
	input.actor.role in {"admin", "ops"}
	input.resource.intent in admin_actions
	input.actor.id != input.resource.requester
}

reason := "not_admin" if {
	not input.actor.role in {"admin", "ops"}
}

reason := "self_approval" if {
	input.actor.id == input.resource.requester
}

reason := "unknown_intent" if {
	not input.resource.intent in admin_actions
}
