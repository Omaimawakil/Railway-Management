// Small display helpers shared by the data screens.

export function formatDate(value) {
  if (!value) return "–";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "–";
  return date.toLocaleString("en-IN", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

// 50 -> "2 d 2 h", 5 -> "5 h"
export function formatOverdue(hours) {
  if (hours === null || hours === undefined) return "–";
  if (hours < 24) return `${hours} h`;
  const days = Math.floor(hours / 24);
  const rest = hours % 24;
  return rest ? `${days} d ${rest} h` : `${days} d`;
}

export function formatScore(value) {
  return typeof value === "number" ? value.toFixed(1) : "–";
}

export function sectionLabel(section) {
  const route = section.origin_station && section.destination_station
    ? ` · ${section.origin_station} to ${section.destination_station}`
    : "";
  return `${section.section_id}${route}`;
}

const pad = (n) => String(n).padStart(2, "0");

// Value for <input type="datetime-local">, e.g. "2026-03-05T00:00"
export function toLocalInput(date) {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

// "Mon, 5 Jan, 02:00–04:30" (plant-local clock, no time-zone conversion)
export function formatWindow(start, end) {
  const s = new Date(start);
  const e = new Date(end);
  if (Number.isNaN(s.getTime()) || Number.isNaN(e.getTime())) return "–";
  const day = { weekday: "short", day: "numeric", month: "short" };
  const time = { hour: "2-digit", minute: "2-digit", hourCycle: "h23" };
  const startDay = s.toLocaleDateString("en-IN", day);
  const endTime = e.toLocaleTimeString("en-IN", time);
  if (s.toDateString() === e.toDateString()) {
    return `${startDay}, ${s.toLocaleTimeString("en-IN", time)}–${endTime}`;
  }
  return `${startDay}, ${s.toLocaleTimeString("en-IN", time)} to ${e.toLocaleDateString("en-IN", day)}, ${endTime}`;
}

export function formatPct(value) {
  return typeof value === "number" ? `${Math.round(value * 10) / 10}%` : "–";
}

export function formatMinutes(minutes) {
  if (minutes === null || minutes === undefined) return "–";
  if (minutes < 60) return `${minutes} min`;
  const h = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return rest ? `${h} h ${rest} min` : `${h} h`;
}

// "tasks_ready" -> "Tasks ready"
export function labelFromKey(key) {
  const text = String(key).replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}
