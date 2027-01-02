/** First the governance of the bank, then the trust engines: that part follows an investigation from start to end. */
export const SCREENS: { path: string; name: string; step: string }[] = [
  { path: "/register", name: "Enterprise Register", step: "Govern the bank" },
  { path: "/access", name: "Access Governance", step: "Govern the bank" },
  { path: "/risk", name: "Technology Risk", step: "Govern the bank" },
  { path: "/controls", name: "Control Assurance", step: "Govern the bank" },
  { path: "/", name: "Trust Universe", step: "Discover" },
  { path: "/investigations", name: "Investigations", step: "Investigate" },
  { path: "/authority", name: "Authority DNA", step: "Investigate" },
  { path: "/drift", name: "Trust Drift", step: "Investigate" },
  { path: "/debt", name: "Trust Debt", step: "Investigate" },
  { path: "/snapshots", name: "Snapshot Comparison", step: "Investigate" },
  { path: "/rehearsal", name: "Breach Rehearsal", step: "Rehearse and contain" },
  { path: "/evidence", name: "Evidence Room", step: "Prove" },
  { path: "/assistant", name: "Research Assistant", step: "Explain" },
  { path: "/changes", name: "Security Change Lab", step: "Before go-live" },
  { path: "/research", name: "Research Lab", step: "Measure" },
];
