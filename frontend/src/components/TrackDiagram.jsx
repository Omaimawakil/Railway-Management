// A route diagram: the one memorable element on the sign-in screen.
// Stations along a line, with a maintenance block marked on one stretch.
const STATIONS = [
  { name: "Ranchi", x: 50 },
  { name: "Muri", x: 175 },
  { name: "Chandil", x: 300 },
  { name: "Tatanagar", x: 425 },
  { name: "Chakradharpur", x: 530 },
];

export default function TrackDiagram() {
  return (
    <svg
      className="track-diagram"
      viewBox="0 0 580 150"
      role="img"
      aria-label="Route diagram of Ranchi, Muri, Chandil, Tatanagar and Chakradharpur, with a maintenance block marked between Chandil and Tatanagar."
    >
      <line className="track-line" x1="50" y1="80" x2="530" y2="80" />
      <line className="track-block" x1="300" y1="80" x2="425" y2="80" />
      <text className="track-note" x="362" y="52" textAnchor="middle">maintenance block</text>
      <line className="track-note-line" x1="362" y1="58" x2="362" y2="72" />
      {STATIONS.map((s) => (
        <g key={s.name}>
          <circle className="track-station" cx={s.x} cy="80" r="8" />
          <text className="track-label" x={s.x} y="115" textAnchor="middle">{s.name}</text>
        </g>
      ))}
    </svg>
  );
}
