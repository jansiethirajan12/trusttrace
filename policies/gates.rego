# The security gates that judge a planned change. TrustTrace sends the facts as `input`; this file decides.
#
# Changing a rule here changes the verdicts, without touching the program. Test every change:
#   docker run --rm -v ./policies:/policies:ro openpolicyagent/opa:1.23.3-static test /policies -v
package trusttrace.gates

gates := [
	{"id": "ownership", "title": "Every new identity has an owner and a purpose"},
	{"id": "approval", "title": "Every permission the change creates was approved, inherited ones included"},
	{"id": "existing-reach", "title": "No existing identity gains a route to something sensitive"},
	{"id": "vendor", "title": "No vendor account can reach something sensitive, and new vendors were reviewed"},
	{"id": "continuity", "title": "Existing work keeps running, and the planned work can actually run"},
	{"id": "powerful-access", "title": "New admin and deploy permissions were reviewed"},
	{"id": "data-protection", "title": "New stores of sensitive data have a protection plan"},
	{"id": "fallback", "title": "Critical services have a fallback for what they newly depend on"},
]

# Gates that a document can satisfy. The others look at facts, which no document can change
documents := {
	"vendor-review": "vendor",
	"access-review": "powerful-access",
	"protection-plan": "data-protection",
	"fallback-plan": "fallback",
}

# One decision per gate, in the order above
decisions := [decision |
	some gate in gates
	decision := {
		"id": gate.id,
		"title": gate.title,
		"status": status(gate.id),
		"reasons": array.concat(problems(gate.id), waiting(gate.id)),
	}
]

problems(id) := object.get(input.problems, id, [])

waiting(id) := [reason |
	some item in input.evidence
	item.status == "missing"
	documents[item.kind] == id
	reason := sprintf("%s: %s", [item.about, item.why])
]

# A fact always outweighs a missing document, and a gate is only "not applicable" if nothing else is known
status(id) := "fail" if {
	count(problems(id)) > 0
} else := "evidence missing" if {
	count(waiting(id)) > 0
} else := "not applicable" if {
	object.get(input.applies, id, true) == false
} else := "pass"
