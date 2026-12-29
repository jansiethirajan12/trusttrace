package trusttrace.gates_test

import data.trusttrace.gates

nothing := {"problems": {}, "applies": {}, "evidence": []}

review := {"kind": "access-review", "about": "ci:x app:y#deploy", "status": "missing", "why": "it is powerful"}

status(id, facts) := [d.status | some d in gates.decisions with input as facts; d.id == id][0]

test_a_plan_without_problems_passes_every_gate if {
	decisions := gates.decisions with input as nothing
	count(decisions) == count(gates.gates)
	every d in decisions { d.status == "pass" }
}

test_a_problem_fails_its_own_gate_only if {
	facts := object.union(nothing, {"problems": {"approval": ["svc:x gets app:y#read"]}})
	failed := [d.id | some d in gates.decisions with input as facts; d.status == "fail"]
	failed == ["approval"]
}

test_a_missing_document_holds_the_gate_back if {
	status("powerful-access", object.union(nothing, {"evidence": [review]})) == "evidence missing"
}

test_a_provided_document_satisfies_the_gate if {
	provided := object.union(review, {"status": "provided"})
	status("powerful-access", object.union(nothing, {"evidence": [provided]})) == "pass"
}

test_a_fact_outweighs_a_document if {
	facts := {"problems": {"vendor": ["it reaches payroll"]}, "applies": {}, "evidence": []}
	status("vendor", facts) == "fail"
}

test_a_gate_that_does_not_apply_says_so if {
	status("fallback", object.union(nothing, {"applies": {"fallback": false}})) == "not applicable"
}

test_every_document_belongs_to_a_gate if {
	every gate in gates.documents { gate in {g.id | some g in gates.gates} }
}
