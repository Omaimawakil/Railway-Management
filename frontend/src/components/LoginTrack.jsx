import { motion, useReducedMotion } from "motion/react";

const STATIONS = [
  { name: "Ranchi", x: 40 },
  { name: "Muri", x: 150 },
  { name: "Chandil", x: 260 },
  { name: "Tatanagar", x: 370 },
  { name: "Chakradharpur", x: 520 },
];

export default function LoginTrack() {
  const reduce = useReducedMotion();
  const draw = (delay) => ({ duration: reduce ? 0 : 0.8, delay: reduce ? 0 : delay, ease: [0.16, 1, 0.3, 1] });
  return <svg className="login-track" viewBox="0 0 570 120" role="img"
    aria-label="Route from Ranchi through Muri, Chandil and Tatanagar to Chakradharpur. Maintenance block between Chandil and Tatanagar.">
    <motion.line className="login-track-line" x1="40" y1="68" x2="520" y2="68"
      initial={reduce ? false : { pathLength: 0 }} animate={{ pathLength: 1 }} transition={draw(1.25)} />
    <motion.line className="login-track-glow" x1="260" y1="68" x2="370" y2="68"
      initial={false} animate={reduce ? { opacity: 0.4 } : { opacity: [0.35, 0.65, 0.35] }}
      transition={reduce ? { duration: 0 } : { duration: 3, delay: 3.9, repeat: Infinity }} />
    <motion.line className="login-track-block" x1="260" y1="68" x2="370" y2="68"
      initial={reduce ? false : { pathLength: 0 }} animate={{ pathLength: 1 }} transition={draw(3.1)} />
    <motion.g className="login-track-annotation" initial={reduce ? false : { opacity: 0 }} animate={{ opacity: 1 }} transition={draw(3.3)}>
      <text x="315" y="36" textAnchor="middle">MAINTENANCE BLOCK</text>
      <line x1="315" y1="42" x2="315" y2="59" />
    </motion.g>
    {STATIONS.map((station, i) => <motion.g key={station.name} className="login-track-station"
      initial={reduce ? false : { opacity: 0 }} animate={{ opacity: 1 }} transition={draw(1.9 + i * 0.22)}>
      <circle cx={station.x} cy="68" r="7" />
      <text className="login-station-name" x={station.x} y="101" textAnchor="middle">{station.name.toUpperCase()}</text>
      <text className="login-station-initial" x={station.x} y="101" textAnchor="middle">{station.name[0]}</text>
    </motion.g>)}
    {!reduce && <motion.circle className="login-track-train" cy="68" r="4" initial={{ cx: 40 }} animate={{ cx: 520 }}
      transition={{ duration: 9, delay: 3.9, repeat: Infinity, ease: "linear" }} />}
  </svg>;
}

