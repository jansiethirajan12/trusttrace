/** Turns the rows of the plan form into what the API expects. */

export type Row = Record<string, string>;
export interface Draft { name: string; kind: string; items: Row[]; permissions: Row[]; delegations: Row[] }

export const KINDS = ["application", "integration", "ai-agent", "cloud-migration", "permission-change"];
export const EMPTY: Draft = { name: "", kind: "permission-change", items: [], permissions: [], delegations: [] };

const APPS_AND_DATA = new Set(["application", "data_asset", "vendor"]);

export function toPlan(d: Draft) {
  const permissions = d.permissions.map((p) => ({ identity: p.identity, resource: p.resource, action: p.action }));
  return {
    name: d.name, kind: d.kind,
    items: d.items.map((i) => ({
      id: i.id, type: i.type, owner: i.owner || null, purpose: i.purpose ?? "", runs_as: APPS_AND_DATA.has(i.type ?? "") ? i.runs_as || null : null,
    })),
    permissions,
    delegations: d.delegations.map((x) => ({ parent: x.parent, child: x.child, mode: "passthrough" })),
    // One approval per approved row, so it is always visible who approved what
    approvals: d.permissions.flatMap((p, i) => {
      const { identity, ...scope } = permissions[i]!;
      return p.approver ? [{ identity, approver: p.approver, scope: [scope] }] : [];
    }),
  };
}
