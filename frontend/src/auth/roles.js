export const DEPARTMENT_ROLE = "Engineering/S&T/TRD";

// Short name shown next to the user's name.
export function roleLabel(user) {
  if (!user) return "";
  if (user.role === DEPARTMENT_ROLE) return user.department ? `${user.department} team` : "Department user";
  return user.role;
}

export function canPlan(user) {
  return !!user && (user.role === "Planner" || user.role === "Admin");
}

// Matches the backend: only Admin and department users may change a task's status.
export function canUpdateTasks(user) {
  return !!user && (user.role === "Admin" || user.role === DEPARTMENT_ROLE);
}

// Matches the backend: Planner, Admin and department users may acknowledge alerts.
export function canAcknowledge(user) {
  return !!user && (user.role === "Planner" || user.role === "Admin" || user.role === DEPARTMENT_ROLE);
}

// Every screen in the app. `allow` is the list of roles that can open it (omit for everyone).
export const NAV_ITEMS = [
  { path: "/", label: "Dashboard", icon: "dashboard", end: true },
  { path: "/health", label: "Section health", icon: "health" },
  { path: "/blocks", label: "Block calendar", icon: "calendar" },
  { path: "/tasks", label: "Urgent tasks", icon: "tasks" },
  { path: "/traffic", label: "Train traffic", icon: "traffic" },
  { path: "/resources", label: "Resources", icon: "resources" },
  { path: "/optimize", label: "Plan a block", icon: "optimize", allow: ["Planner", "Admin"] },
  { path: "/plans", label: "Saved plans", icon: "plans" },
  { path: "/reports", label: "Reports", icon: "reports" },
  { path: "/alerts", label: "Alerts", icon: "alerts" },
  { path: "/settings", label: "Settings", icon: "settings" },
];

export function navFor(user) {
  return NAV_ITEMS.filter((item) => !item.allow || (user && item.allow.includes(user.role)));
}

// Plain-language list of what the signed-in user can do (matches the backend's rules).
export function capabilitiesFor(user) {
  if (!user) return [];
  switch (user.role) {
    case "Admin":
      return [
        "See every task, alert, section and plan.",
        "Plan blocks and replan when conditions change.",
        "Update any task's status and acknowledge any alert.",
        "Create users.",
      ];
    case "Planner":
      return [
        "See every task, alert, section and plan.",
        "Plan blocks and replan when conditions change.",
        "Refresh and acknowledge alerts.",
      ];
    case DEPARTMENT_ROLE:
      return [
        `See the urgent tasks and alerts of ${user.department || "your department"}.`,
        `Update the status of ${user.department || "your department"} tasks.`,
        "Acknowledge your department's alerts.",
        "View plans made by planners.",
      ];
    default:
      return ["View tasks, alerts, section health and plans. You cannot change anything."];
  }
}
