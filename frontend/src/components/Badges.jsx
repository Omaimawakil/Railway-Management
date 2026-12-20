// The word is always shown, so colour is never the only signal.
export function SeverityBadge({ value }) {
  const name = (value || "").toLowerCase();
  const tone = name === "critical" ? "sev-critical" : name === "high" ? "sev-high" : name === "medium" ? "sev-watch" : "sev-other";
  return <span className={`badge ${tone}`}>{value || "–"}</span>;
}

export function StatusBadge({ value }) {
  const name = (value || "").toLowerCase();
  let tone = "sev-other";
  if (name === "open" || name === "conflict" || name === "delayed" || name === "maintenance" || name === "low") {
    tone = "sev-critical";
  } else if (name === "acknowledged" || name === "on leave" || name === "watch") {
    tone = "sev-high";
  } else if (name === "available" || name === "adequate" || name === "on time" || name === "completed" || name === "good") {
    tone = "sev-healthy";
  } else if (name === "in progress" || name === "deployed") {
    tone = "sev-info";
  } else if (name === "planned") {
    tone = "sev-planned";
  }
  return <span className={`badge ${tone}`}>{value || "–"}</span>;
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
