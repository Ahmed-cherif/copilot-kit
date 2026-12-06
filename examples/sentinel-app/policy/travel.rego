# Travel policy pack: one decision point, named reasons, obligations.
#
#   opa check --strict policy/
#   opa test policy/ --verbose
#
# Illustrative caps. The live values live in data.sentinel.travel.travel_policies and
# are versioned; this file holds the rules, not the numbers.

package sentinel.travel
import rego.v1

default allow := false
default reason := "no_rule_matched"

desk_cap := data.sentinel.travel.policies.desk_cap
finance_cap := data.sentinel.travel.policies.finance_cap

allow if {
	input.action == "travel.approve"
	input.actor.tenant == input.resource.tenant
	input.actor.id != input.resource.requester
	input.args.cost_centre_valid
	input.args.entry_requirements_met
	input.args.risk_level != "high"
	input.args.budget_amount <= finance_cap
}

reason := "budget_exceeded" if {
	input.args.budget_amount > finance_cap
}

reason := "cost_centre_invalid" if {
	not input.args.cost_centre_valid
}

reason := "entry_not_satisfied" if {
	not input.args.entry_requirements_met
}

reason := "risk_requires_security" if {
	input.args.risk_level == "high"
}

reason := "self_approval" if {
	input.actor.id == input.resource.requester
}

reason := "tenant_scope" if {
	input.actor.tenant != input.resource.tenant
}

# The approval chain is an obligation, not a reason: the caller applies it.
obligations := {"approvers": approvers} if {
	approvers := data.sentinel.travel.approval_chain(input.args)
}

obligations := {"redact_passport": true} if {
	input.args.contains_passport_data
}

---

package sentinel.travel
import rego.v1

approval_chain(args) := chain if {
	chain := [x |
		x := data.sentinel.travel.approvers[_]
		x.condition(args)
	]
}
