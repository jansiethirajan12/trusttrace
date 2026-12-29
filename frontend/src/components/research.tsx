/** What the research will measure. Nothing has been run, so there is no result to show and no button that pretends to. */
const EXPERIMENTS: [measure: string, question: string][] = [
  ["Hidden relationships", "Of the links nobody declared, how many are found (recall), and how many finds are real (precision)?"],
  ["Authority lineage", "How often is the route of a permission reconstructed exactly?"],
  ["Authority inflation", "How well are identities with unapproved authority told apart from the rest?"],
  ["Drift delay", "How many days pass between the first deviation and the alert?"],
  ["False alarms", "How often is a healthy identity reported?"],
  ["Attack path coverage", "How many of the possible routes does the rehearsal find?"],
  ["Rehearsal time", "How long does a rehearsal take as the company grows?"],
  ["Effect of fixes", "How much exposure does the recommended fix remove?"],
  ["Disruption", "How much legitimate work would the recommended fix stop?"],
  ["Traceability", "Can every statement in a finding be followed to a stored record?"],
];

export function ResearchLab() {
  return (
    <div className="max-w-4xl p-6">
      <h1 className="text-xl font-semibold">Research Lab</h1>
      <p className="mt-2 mb-6 max-w-2xl">No experiment has been run yet, so there are no results. The plan is to compare three approaches: fixed rules, the trust graph, and the trust graph with time.</p>
      <table className="w-full">
        <thead className="table-head"><tr><th>Measure</th><th>Question</th><th>State</th></tr></thead>
        <tbody>
          {EXPERIMENTS.map(([measure, question]) => (
            <tr key={measure} className="border-line border-b align-baseline"><td className="py-2.5 pr-6 whitespace-nowrap">{measure}</td><td className="text-muted pr-6">{question}</td><td>pending</td></tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
