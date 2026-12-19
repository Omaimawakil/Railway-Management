// The word is always shown, so colour is never the only signal.
export function SeverityBadge({ value }) {
  const name = (value || "").toLowerCase();
  const tone = name === "critical" ? "sev-critical" : name === "high" ? "sev-high" : "sev-other";
  return <span className={`badge ${tone}`}>{value || "–"}</span>;
}

export function StatusBadge({ value }) {
  const tone = value === "Open" ? "sev-critical" : value === "Acknowledged" ? "sev-high" : "sev-other";
  return <span className={`badge ${tone}`}>{value}</span>;
}

// Section health: Critical / At Risk / Watch / Healthy
export function HealthBadge({ value }) {
  const tone = value === "Critical" ? "sev-critical" : value === "At Risk" ? "sev-high" : value === "Watch" ? "sev-watch" : "sev-healthy";
  return <span className={`badge ${tone}`}>{value}</span>;
}

// Traffic impact of a plan option: High is bad, Low is good
export function ImpactBadge({ value }) {
  const tone = value === "High" ? "sev-critical" : value === "Medium" ? "sev-high" : "sev-healthy";
  return <span className={`badge ${tone}`}>{value}</span>;
}
