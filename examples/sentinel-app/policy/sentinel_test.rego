# Sentinel policy tests. Negative tests for every rule, at least one positive per capability.
# opa test policy/ --verbose --coverage --threshold=90

package sentinel.intake_test
import rego.v1
import data.sentinel.intake

test_missing_required_is_denied if {
	not intake.allow with input as {
		"actor": {"tenant": "a", "role": "analyst"},
		"resource": {"tenant": "a"},
		"action": "intake.accept",
		"args": {"goal": "x"},
	}
}

test_complete_request_is_allowed if {
	intake.allow with input as {
		"actor": {"tenant": "a", "role": "analyst"},
		"resource": {"tenant": "a"},
		"action": "intake.accept",
		"args": {
			"goal": "summarise revenue",
			"data_sources": "finance mart",
			"success_criteria": "cited summary",
			"budget_usd": 5,
			"deadline": "24h",
		},
	}
}

test_budget_above_cap_is_denied if {
	not intake.allow with input as {
		"actor": {"tenant": "a", "role": "analyst"},
		"resource": {"tenant": "a"},
		"action": "intake.accept",
		"args": {
			"goal": "g", "data_sources": "d", "success_criteria": "s",
			"budget_usd": 500, "deadline": "24h",
		},
	}
}

test_cross_tenant_is_denied if {
	not intake.allow with input as {
		"actor": {"tenant": "a", "role": "analyst"},
		"resource": {"tenant": "b"},
		"action": "intake.accept",
		"args": {
			"goal": "g", "data_sources": "d", "success_criteria": "s",
			"budget_usd": 1, "deadline": "24h",
		},
	}
}

---

package sentinel.mcp_test
import rego.v1
import data.sentinel.mcp

test_unknown_tool_is_denied if {
	not mcp.allow with input as {
		"actor": {"tenant": "a", "role": "analyst"},
		"resource": {"tenant": "a", "tool": "drop_database"},
		"action": "mcp.execute",
		"args": {},
	}
}

test_known_tool_is_allowed if {
	mcp.allow with input as {
		"actor": {"tenant": "a", "role": "analyst"},
		"resource": {"tenant": "a", "tool": "search_corpus"},
		"action": "mcp.execute",
		"args": {"query": "x"},
	}
}

test_destructive_requires_approval if {
	not mcp.allow with input as {
		"actor": {"tenant": "a", "role": "admin"},
		"resource": {"tenant": "a", "tool": "issue_refund"},
		"action": "mcp.execute",
		"args": {"amount": 10},
		"context": {"approved": false},
	}
}

---

package sentinel.sql_test
import rego.v1
import data.sentinel.sql

test_write_attempt_is_denied if {
	not sql.allow with input as {
		"actor": {"tenant": "a", "role": "analyst"},
		"tenant": "a",
		"action": "sql.execute",
		"args": {"sql": "delete from fact_orders where tenant_id = 'a'"},
	}
}

test_select_without_tenant_is_denied if {
	not sql.allow with input as {
		"actor": {"tenant": "a", "role": "analyst"},
		"tenant": "a",
		"action": "sql.execute",
		"args": {"sql": "select count(*) from fact_orders"},
	}
}

test_select_with_tenant_is_allowed if {
	sql.allow with input as {
		"actor": {"tenant": "a", "role": "analyst"},
		"tenant": "a",
		"action": "sql.execute",
		"args": {"sql": "select count(*) from fact_orders where tenant_id = 'a'"},
	}
}

---

package sentinel.admin_test
import rego.v1
import data.sentinel.admin

test_non_admin_is_denied if {
	not admin.allow with input as {
		"actor": {"tenant": "a", "role": "analyst", "id": "u1"},
		"resource": {"tenant": "a", "intent": "approve", "requester": "u2"},
		"action": "admin.action",
	}
}

test_self_approval_is_denied if {
	not admin.allow with input as {
		"actor": {"tenant": "a", "role": "admin", "id": "u1"},
		"resource": {"tenant": "a", "intent": "approve", "requester": "u1"},
		"action": "admin.action",
	}
}

test_admin_approval_is_allowed if {
	admin.allow with input as {
		"actor": {"tenant": "a", "role": "admin", "id": "u1"},
		"resource": {"tenant": "a", "intent": "approve", "requester": "u2"},
		"action": "admin.action",
	}
}
