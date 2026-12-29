/** The shape of the API's answers. The tests compare these types with stored, real answers in src/samples. */

export type Status = "declared" | "observed" | "inferred" | "simulated";

export interface Account { username: string; role: string; active: boolean }

export interface Overview {
  snapshot: string; as_of: string; records_begin: string; identities: number; unregistered: number;
  hidden_links: number; drift_alerts: number; trust_debt: number;
}

export interface GraphNode {
  id: string; type: string; name: string; owner: string | null; registered: boolean; status: string;
  criticality: number; data_class: string | null; drift: number;
}

export interface GraphEdge {
  source: string; target: string; kind: string; status: string; confidence: number; since: string; detail: string;
  evidence: string[];
}

export interface TrustGraph { at: string; nodes: GraphNode[]; edges: GraphEdge[] }

export interface GraphChanges {
  since: string; until: string; new_nodes: string[]; new_edges: GraphEdge[]; gone_edges: GraphEdge[]; changed_edges: GraphEdge[];
}

export interface Snapshot { label: string; as_of: string; stored_at: string; current: boolean }

export interface Power { permission: string; approved: boolean; weight: number }

export interface IdentityChange {
  identity: string; gained: Power[]; lost: Power[]; drift_before: number; drift_after: number; debt_before: number; debt_after: number;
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

export interface Issue { rule: string; detail: string; evidence: string[] }

export interface Identity extends IdentityRow { name: string; purpose: string; created_at: string; issues: Issue[] }

export interface HeldPermission {
  resource: string; action: string; approved: boolean; unapproved_weight: number; chain: string[]; basis: string;
}

export interface Authority {
  identity: string; unapproved_share: number; approved_weight: number; unapproved_weight: number; permissions: HeldPermission[];
}

export interface Lineage {
  identity: string; permission: string; accountable_human: string | null; chain: { identity: string; approval: string | null }[];
  approval_lost_at: string | null; times_used: number; evidence: string[];
}

export interface Use {
  resource: string; action: string; verdict: string; times_used: number; refused: number; last_used: string | null; evidence: string[];
}

export interface DriftSignal { date: string; dimension: string; rule: string; detail: string; confidence: number; evidence: string[] }

export interface Drift {
  identity: string; score: number; pattern: string; alert_line: number; by_dimension: Record<string, number | undefined>;
  first_alert: string | null; history: { date: string; score: number }[]; timeline: DriftSignal[];
}

export interface AttackPath { nodes: string[]; states: string[]; rules: string[]; target: string; needs_approval: boolean }

export interface Rehearsal {
  warning: string; assumptions: string[]; identity: string; exposure: number; targets: Record<string, number | undefined>;
  direct: string[]; indirect: string[]; identities: string[]; path_count: number; path_count_is_minimum: boolean;
  paths: AttackPath[]; notable_paths: Record<string, AttackPath | null>; rules: Record<string, string | undefined>;
}

export interface Fix { kind: string; identity: string; ref: string; resource?: string; action?: string }

export interface Outcome {
  action: string; exposure_before: number; exposure_after: number; reduction: number; paths_before: number; paths_after: number;
  now_safe: string[]; still_exposed: string[]; work_broken: string[]; work_slowed: string[]; breaks_nothing_known: boolean;
  note: string; fixes: Fix[];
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

export interface FindingRow { seq: number; recorded_at: string; recorded_by: string; hash: string; id: string; subject: string; rules: string[] }

export interface IdentityFinding {
  id: string; identity: string; rules: string[]; assessed_at: string;
  observed: {
    issues: Issue[];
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
