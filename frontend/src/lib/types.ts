/** The shape of the API's answers. The tests compare these types with stored, real answers in src/samples. */

export type Status = "declared" | "observed" | "inferred" | "simulated" | "planned";

export interface Account { username: string; role: string; active: boolean }

export interface Overview {
  snapshot: string; as_of: string; records_begin: string; identities: number; unregistered: number;
  hidden_links: number; drift_alerts: number; trust_debt: number;
  alert_line: number; detections: Record<string, number | undefined>;
}

export interface GraphNode {
  id: string; type: string; name: string; owner: string | null; registered: boolean; status: string;
  criticality: number; data_class: string | null; drift: number;
}

export interface GraphEdge {
  source: string; target: string; kind: string; status: string; classification: string; confidence: number; since: string;
  last_seen: string | null; detail: string;
  evidence: string[];
}

export interface TrustGraph { at: string; nodes: GraphNode[]; edges: GraphEdge[] }

export interface GraphChanges {
  since: string; until: string; new_nodes: string[]; new_edges: GraphEdge[]; gone_edges: GraphEdge[]; changed_edges: GraphEdge[];
}

export interface Snapshot { label: string; as_of: string; stored_at: string; current: boolean }

export interface Power { permission: string; approved: boolean; weight: number }

export interface IdentityChange {
  identity: string; gained: Power[]; lost: Power[]; no_longer_approved: Power[]; now_approved: Power[]; drift_before: number; drift_after: number; debt_before: number; debt_after: number;
}

export interface SnapshotComparison {
  before: Overview; after: Overview; new_nodes: string[]; gone_nodes: string[];
  changed_nodes: { id: string; field: string; before: string | null; after: string | null }[];
  new_edges: GraphEdge[]; gone_edges: GraphEdge[];
  changed_edges: { source: string; target: string; kind: string; before: string; after: string }[];
  identities: IdentityChange[];
}

export interface IdentityRow {
  id: string; type: string; owner: string | null; status: string; registered: boolean; permissions: number;
  unapproved_share: number; drift: number; pattern: string; trust_debt: number;
}

/** What a recorded finding keeps of a problem. Entries recorded before confidence was explained have only the first three. */
export interface RecordedIssue {
  rule: string; detail: string; evidence: string[]; severity?: string; confidence?: number; why?: string; affected?: string[];
}

export interface Issue {
  id: string; rule: string; title: string; identity: string; detail: string; severity: string; confidence: number; why: string;
  affected: string[]; first_seen: string | null; last_seen: string | null; evidence: string[];
}

export interface IssueDetails {
  issue: Issue; affected: { id: string; type: string; is_identity: boolean }[];
  timeline: { at: string; record: string; kind: string; text: string }[]; capabilities: string[];
}

export interface Delegation {
  id: string; parent: string; child: string; mode: string; status: string; since: string; verdict: string; attenuates: boolean;
  received: string[]; beyond_parent: string[]; unapproved: string[]; withheld: string[]; evidence: string[];
}

export interface Instance {
  id: string; in_inventory: boolean; host: string | null; started_at: string | null; ended_at: string | null; events: number;
}

export interface RecordCheck { label: string; intact: boolean | null; message: string }

export interface Identity extends IdentityRow { name: string; purpose: string; created_at: string; issues: Issue[];
  credentials: { id: string; created_at: string; expires_at: string | null; stored_in: string | null }[];
}

export interface HeldPermission {
  resource: string; action: string; approved: boolean; unapproved_weight: number; chain: string[]; basis: string;
  data_class: string | null;
}

export interface Authority {
  identity: string; unapproved_share: number; approved_weight: number; unapproved_weight: number; permissions: HeldPermission[];
}

export interface Lineage {
  identity: string; permission: string; accountable_human: string | null; chain: { identity: string; approval: string | null }[];
  approval_lost_at: string | null; times_used: number; evidence: string[];
  delegated_by: string | null; how: string; basis: string; credentials: string[]; instances: string[]; other_sources: string[];
  target: { id: string; type: string; criticality: number; data_class: string | null }; capabilities: { id: string; criticality: number }[];
}

export interface Use {
  resource: string; action: string; verdict: string; times_used: number; refused: number; last_used: string | null; evidence: string[];
}

export interface DriftSignal { date: string; resolved: string | null; dimension: string; rule: string; detail: string; confidence: number; evidence: string[] }

export interface Drift {
  identity: string; score: number; pattern: string; alert_line: number; by_dimension: Record<string, number | undefined>;
  first_alert: string | null; history: { date: string; score: number }[]; timeline: DriftSignal[];
}

export interface AttackPath { nodes: string[]; states: string[]; rules: string[]; target: string; needs_approval: boolean }

export interface Rehearsal {
  warning: string; assumptions: string[]; identity: string; exposure: number; targets: Record<string, number | undefined>;
  credential: string; without_rules: string[];
  direct: string[]; indirect: string[]; identities: string[]; path_count: number; path_count_is_minimum: boolean; path_step_limit: number;
  downstream: { id: string; steps: number }[]; containment_points: { state: string; protects: string[]; removes: number; share: number }[];
  paths: AttackPath[]; notable_paths: Record<string, AttackPath | null>; rules: Record<string, string | undefined>;
}

/** What the attacker is assumed to have. Left empty, it is the whole identity and every rule. */
export interface Attack { identity: string; credential?: string; without_rules?: string[] }

export interface Credential {
  id: string; registered: boolean; created_at: string | null; expires_at: string | null; stored_in: string | null;
  still_works: boolean; last_used: string | null; also_used_by: string[];
}

export interface Debt {
  total: number; unit: string; by_kind: Record<string, number | undefined>;
  history: { date: string; points: number }[]; if_ignored: { date: string; points: number }[];
  identities: { identity: string; points: number }[];
  solved: { identity: string; problem: string; detail: string; from: string; until: string; evidence: string[] }[];
  combinations: { identity: string; problems: string[]; worst_alone: number; together: number }[];
  fix_first: { identity: string; problem: string; detail: string; open_since: string; saves: number; evidence: string[] }[];
}

export interface Fix { kind: string; identity: string; ref: string; resource?: string; action?: string }

export interface Outcome {
  action: string; exposure_before: number; exposure_after: number; reduction: number; paths_before: number; paths_after: number;
  now_safe: string[]; still_exposed: string[]; work_broken: string[]; services_disrupted: string[]; work_slowed: string[]; breaks_nothing_known: boolean;
  note: string; counts_are_minimum: boolean; fixes: Fix[];
}

export interface Containment { warning: string; assumptions: string[]; identity: string; recommendation: Outcome | null; options: Outcome[] }

export interface ProjectRow {
  id: string; name: string; kind: string; owner: string; summary: string; go_live: string; verdict: string; failed_gates: string[];
}

export interface Gate { id: string; title: string; status: string; reasons: string[] }

export interface Relationship { source: string; target: string; kind: string; detail: string }

export interface Assessment {
  id: string; project: string; name: string; kind: string; assessed_at: string; rules: string[]; judged_by?: string; verdict: string; gates: Gate[];
  required_evidence: { kind: string; about: string; status: string; why: string }[];
  impact: {
    new_identities: string[]; new_systems: string[]; new_trust_relationships: Relationship[]; new_privilege_dependencies: Relationship[];
    existing_items_named: string[]; existing_systems_newly_reachable: string[];
    unapproved_authority: { identity: string; permission: string; weight: number; chain: string[] }[];
    added_exposure: number; removed_exposure: number; path_counts_are_minimum: boolean;
    reach: {
      identity: string; is_new: boolean; before: number; after: number; new_targets: string[]; relies_on: string[];
      new_path_count: number; new_paths: { nodes: string[]; rules: string[] }[];
    }[];
    disruption: { work_that_stops: { name: string; documented: boolean }[]; planned_but_impossible: unknown[] };
  };
  safer_version: {
    changes: { suggestion: string; exposure_saved: number; unapproved_authority_saved: number; work_kept: string[] }[];
    verdict: string; gates: Gate[]; added_exposure: number;
  } | null;
  assumptions: string[];
}

/** Several projects at once. `needs` is empty if leaving out a single project would not avoid it. */
export interface TogetherAnswer {
  warning: string; verdict: string; gates: Gate[]; added_exposure: number; removed_exposure: number; assumptions: string[];
  projects: { id: string; name: string; verdict: string; added_exposure: number; removed_exposure: number }[];
  only_together: { kind: string; subject: string; detail: string; needs: string[]; route: string[] }[];
}

export interface FindingRow { seq: number; recorded_at: string; recorded_by: string; hash: string; id: string; subject: string; rules: string[] }

export interface IdentityFinding {
  id: string; identity: string; rules: string[]; assessed_at: string;
  observed: {
    issues: RecordedIssue[];
    relationships: FoundRelationship[];
    lineage: { permission: string; chain: string[]; approval_lost_at: string | null; times_used: number; evidence: string[] }[];
  };
  inferred: { relationships: FoundRelationship[] };
  calculated: {
    authority_inflation: number; contributions: { permission: string; weight: number }[];
    drift: { score: number; by_dimension: Record<string, number | undefined>; timeline: DriftSignal[] }; trust_debt: number;
  };
  simulated: {
    targets: Record<string, number | undefined>; paths: { nodes: string[]; rules: string[] }[]; path_count: number;
    path_count_is_minimum: boolean; recommendation: Omit<Outcome, "fixes"> | null;
    business_impact?: {
      services_disrupted: { id: string; criticality: number }[]; data_exposed: { id: string; data_class: string }[]; would_feel_it: { id: string; steps: number }[];
    };
  };
  assumptions: string[];
}

export interface FoundRelationship {
  from: string; to: string; kind: string; confidence: number; first_seen: string; last_seen: string; explanation: string; evidence: string[];
}

export interface LedgerEntry {
  seq: number; recorded_at: string; previous: string; hash: string;
  payload: { finding: IdentityFinding | Assessment; snapshot: string; recorded_by: string };
}

export interface Verification { intact: boolean; message: string; head: string; note: string }

export interface Writer { name: string; is_model: boolean; leaves_computer: boolean }

export interface AssistantFact { id: string; status: string; text: string; evidence: string[] }

export interface AssistantAnswer {
  task: string; about: string; writer: string; note: string;
  statements: { text: string; kind: string; status: string; sources: string[] }[];
  withheld: { text: string; reason: string }[]; facts: AssistantFact[];
}

/** A mean with its 95% interval. All three are null when there was nothing to measure. */
export type Interval = { mean: number; low: number; high: number; n: number } | { mean: null; low: null; high: null; n: number };
type Measures = Record<string, Interval | undefined>;
export type Approach = "static" | "graph" | "temporal";
export type Reaction = "disable" | "revoke-unapproved" | "recommended";
export type DataSet = "company" | "random" | "damaged";

export interface ResearchResults {
  state: "current" | "outdated";
  setup: { test_seeds: number[]; calibration_seeds: number[]; datasets: Record<DataSet, string>; verdict_rule: string };
  hypotheses: { id: string; claim: string; rule: string; verdict: string; differences: Partial<Record<DataSet, Measures>> }[];
  summary: Record<DataSet, { approaches: Record<Approach, Measures>; containment: Record<Reaction, Measures>; evidence: { all: Measures } }>;
  timing: { computer: string; rows: { copies: number; nodes: number; events: number; seconds: { discover: number; drift: number; rehearse: number; contain: number } }[] };
}

export type Research = { state: "pending" } | ResearchResults;

export interface ExperimentSettings {
  problems: "random" | "company"; first: number; companies: number; lost_events: number; lost_traces: number; lost_approvals: number;
}

export interface ExperimentList {
  caution: string; problem: string | null; running: { settings: ExperimentSettings; by: string; done: number; of: number } | null;
  done: { id: number; at: string; by: string; settings: ExperimentSettings; same_code: boolean }[];
}

export interface Experiment {
  id: number; at: string; by: string; settings: ExperimentSettings; fingerprint: string;
  result: {
    summary: { approaches: Record<Approach, Measures>; containment: Record<Reaction, Measures> };
    change: Record<Approach, Measures> | null; matches_published: boolean | null;
  };
}

// --- governance ---

export interface Organisation { id: string; name: string; about: string; today: string; fixed_day: boolean }

export interface GovernanceField { name: string; label: string; type: string; options: string[]; required: boolean; decided: boolean }

export interface GovernanceKind {
  name: string; label: string; plural: string; meaning: string; prefixes: string[]; statuses: string[]; fields: GovernanceField[]; owners: string[];
}

export interface GovernanceModel { kinds: GovernanceKind[]; relations: { name: string; source: string; target: string; says: string }[] }

export interface OpenQuestion {
  rule: string; nature: "missing" | "overdue" | "contradiction"; record: string; kind: string; name: string;
  what: string; why: string; next: string; involved: string[];
}

export interface RegisterRow { id: string; kind: string; name: string; status: string; owners: Record<string, string | null>; questions: number }

export interface RegisterSummary { organisation: Organisation; counts: Record<string, number>; records: RegisterRow[]; questions: OpenQuestion[] }

export interface RecordLink {
  id: number; relation: string; sentence: string; other: string; other_name: string; other_kind: string; outgoing: boolean;
  basis: "declared" | "observed" | "inferred"; since: string; note: string;
}

export interface RegisterRecord {
  id: string; kind: string; name: string; status: string; version: number; values: Record<string, string | boolean | null>; roles: string[];
  owners: { role: string; owner: string; name: string; since: string; until: string | null; reason: string; approved_by: string | null }[];
  links: RecordLink[]; questions: OpenQuestion[];
  history: { at: string; by: string; action: string; record: string; other: string | null; reason: string; before: Record<string, unknown>; after: Record<string, unknown> }[];
}

export interface Affected { id: string; name: string; kind: string; certain: boolean; route: { id: string; name: string; sentence: string; basis: string }[] }

export interface RegisterTrace { start: string; warning: string; could_affect: Affected[]; rests_on: Affected[] }

export interface Named { id: string; name: string }

export interface AccessIdentity extends Named {
  type: string; department: string | null; status: string; manager: string | null; access: number; privileged: number; last_used: string | null; questions: number;
}

export interface AccessRequestRow {
  id: number; identity: string; name: string; what: string; permissions: string[]; basis: string; last_day: string | null; requested_by: string;
  reason: string; status: string; made_on: string;
  decisions: { step: string; person: string; approve: boolean; reason: string; day: string }[];
  missing: { step: string; meaning: string; why: string; able: Named[] }[];
}

export interface ReviewEntry {
  id: number; identity: string; name: string; what: string; last_used: string | null; ended: boolean;
  person: string | null; keep: boolean | null; reason: string | null; day: string | null; able: Named[];
}

export interface AccessReview { id: number; name: string; scope: string; due: string; opened_on: string; closed_on: string | null; items: ReviewEntry[] }

export interface AccessSummary {
  organisation: Organisation; acting_as: string | null; may_choose: boolean; actors: (Named & { department: string | null })[];
  identities: AccessIdentity[]; questions: OpenQuestion[]; requests: AccessRequestRow[]; reviews: AccessReview[];
  roles: (Named & { purpose: string; department: string | null; types: string[]; owner: string; included: string[]; eligible: string[] })[];
  permissions: { id: string; application: string; label: string; privileged: boolean }[];
  conflicts: { name: string; why: string; first: string[]; second: string[] }[];
  policy: Record<string, number | string[]>;
}

export interface AccessRight {
  id: number; what: string; role: string | null; permissions: string[]; privileged: string[]; basis: string; since: string; last_day: string | null; active: boolean;
  reason: string; approved_by: string | null; last_used: string | null; confirmed_on: string | null; review_due: string;
}

export interface AccessView {
  id: string; name: string; type: string; department: string | null; purpose: string; status: string; manager: string | null; owner: string | null; last_used: string | null;
  access: AccessRight[]; can: { permission: string; application: string; privileged: boolean; through: string[] }[];
  conflicts: { name: string; why: string; first: string[]; second: string[] }[];
  passed: { id: number; permission: string; giver: string; receiver: string; since: string; reason: string; works: boolean }[];
  requests: AccessRequestRow[]; reviews: ReviewEntry[]; questions: OpenQuestion[]; related: Named[];
}

export interface AccessPlan {
  identity: string; kind: "joiner" | "mover" | "leaver"; department: string | null; role: string | null;
  items: {
    action: "remove" | "keep" | "request"; what: string; why: string; permissions: string[]; privileged: string[]; applications: string[];
    owners: string[]; approval: string; confirmation: string;
  }[];
  possible: string[]; conflicts_if_nothing_removed: string[]; conflicts_afterwards: string[]; passed_on: string[]; responsibilities: string[];
  reports: string[]; implications: string[]; allowed: Named[]; seal: string;
}

export interface RiskLevel { name: string; meaning: string }

/** How this bank rates a risk. It is data that an administrator writes, and every version is kept. */
export interface RiskMethodBody {
  likelihood: RiskLevel[]; impact: RiskLevel[]; areas: string[]; ratings: string[]; matrix: string[][];
  lowers: { effective: number; partly: number }; axis: Record<string, string>; combine: string; most: number;
  appetite: Record<string, string>; review_days: Record<string, number>; escalate_days: Record<string, number>; escalate_to: string;
  accept: Record<string, { by: string[]; days: number }>; second_line: string[];
}

export interface RiskMethod { version: number; made_by: string; made_on: string; reason: string; body: RiskMethodBody }

export interface RiskRating { inherent: string; residual: string; why: string[] }

export interface RiskRow extends Named {
  category: string; status: string; owner: string | null; inherent: string | null; residual: string | null; appetite: string; above: boolean | null;
  outdated: boolean; accepted_until: string | null; escalated: boolean; questions: number;
}

export interface RiskSummary {
  organisation: Organisation; acting_as: string | null; may_choose: boolean; actors: (Named & { department: string | null })[];
  risks: RiskRow[]; questions: OpenQuestion[]; concerns: { question: OpenQuestion; risks: Named[] }[]; methods: RiskMethod[]; targets: Named[];
}

export interface RiskAssessment extends RiskRating {
  id: number; method: number; scenario: string; likelihood: number; likelihood_name: string; likelihood_reason: string; likelihood_after: number; impact_after: number;
  impacts: Record<string, number>; impact_names: Record<string, string>; impact_reason: string;
  controls: { control: string; name: string; nature: string; conclusion: string; meaning: string; reason: string }[];
  person: string; day: string; confirmed: boolean | null; decided_by: string | null; decision_reason: string | null; decided_on: string | null;
}

export interface RiskAction {
  id: number; what: string; owner: string; due: string; late: boolean; done_on: string | null; done_by: string | null; note: string | null; evidence: string | null; able: Named[];
}

export interface RiskTreatment {
  id: number; kind: string; plan: string; rating: string; until: string | null; proposed_by: string; proposed_on: string; agreed: boolean | null;
  decided_by: string | null; decision_reason: string | null; decided_on: string | null; ended_on: string | null; ended_because: string | null; actions: RiskAction[];
}

export interface RiskControl extends Named { nature: string; status: string; standing: string; evidence: string[]; design: string; operation: string; possible: string[] }

export interface RiskView extends RiskRow {
  cause: string; event: string; impact: string; source: string | null; affects: Named[]; reach: (Named & { kind: string; route: string[]; certain: boolean })[];
  controls: RiskControl[]; current: RiskAssessment | null; now: { outdated: string[]; rating: RiskRating | null } | null; waiting: RiskAssessment | null;
  confirmers: Named[]; treatment: RiskTreatment | null; proposal: RiskTreatment | null; deciders: Named[]; advice: { what: string; would_give: string | null }[];
  obstacles: string[]; closers: Named[]; evidence: Named[]; past_assessments: RiskAssessment[]; past_treatments: RiskTreatment[];
  open_questions: OpenQuestion[]; history: RegisterRecord["history"];
}

/** What the tests and the evidence allow one to say today. Always calculated by the server, never stored. */
export interface Conclusion { code: string; says: string; good: boolean; why: string[]; next: string | null; test: number | null }

export interface ControlRow extends Named {
  owner: string | null; status: string; nature: string; frequency: string; design: Conclusion; operation: Conclusion; counts: boolean; questions: number;
}

export interface ControlSummary {
  organisation: Organisation; acting_as: string | null; may_choose: boolean; actors: (Named & { department: string | null })[];
  controls: ControlRow[]; questions: OpenQuestion[]; risks: Named[]; applications: Named[];
  standard: {
    questions: Record<string, string>; ways: Record<string, string>; sample: Record<string, number>; tolerated: number; largest_file: number; file_types: string[];
  };
}

export type Aspect = "design" | "operation";

export interface ControlTest {
  id: number; aspect: Aspect; way: string; procedure: string; finding: string; answers: { question: string; answer: "yes" | "no" | "unknown"; reason: string }[];
  period_start: string | null; period_end: string | null; population: number | null; sample: number; passed: number | null; failed: number | null; unknown: number | null;
  needed: number | null; evidence: Named[]; person: string; day: string; says: Conclusion; confirmed: boolean | null; decided_by: string | null;
  decision_reason: string | null; decided_on: string | null; deficient: boolean; issue: string | null; able: Named[];
}

export interface Submission {
  id: number; content: string; reference: string | null; file_name: string | null; file_size: number | null; sha256: string | null; person: string; day: string;
  outcome: string | null; decided_by: string | null; remark: string | null; decided_on: string | null;
}

export interface ControlEvidence extends Named {
  status: string; description: string; owner: string | null; period_start: string | null; period_end: string | null; valid_until: string | null; due: string | null;
  late: boolean; remark: string | null; submissions: Submission[]; may_submit: Named[]; may_review: Named[];
}

export interface ControlIssue extends Named {
  status: string; severity: string; owner: string | null; description: string; due: string | null; late: boolean; aspect: Aspect; repaired: string | null;
  repaired_by: string | null; repaired_on: string | null; may_repair: Named[]; obstacles: string[]; closers: Named[];
}

export interface ControlView extends ControlRow {
  objective: string; evidence_needed: string; category: string | null; scope: string | null; testing: string | null; risks: Named[]; applications: Named[];
  possible: string[]; tests: ControlTest[]; evidence: ControlEvidence[]; issues: ControlIssue[]; testers: Named[]; switchers: Named[];
  open_questions: OpenQuestion[]; history: RegisterRecord["history"];
}
