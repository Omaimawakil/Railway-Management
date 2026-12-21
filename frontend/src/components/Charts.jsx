// Lightweight plain-SVG charts so the bundle stays small and tests run without ResizeObserver shims.

export function DonutChart({ segments, centerValue, centerLabel, title, hideLegendValues = false }) {
  const total = segments.reduce((sum, s) => sum + (Number(s.value) || 0), 0);
  const r = 42;
  const c = 2 * Math.PI * r;
  let offset = 0;

  return (
    <div className="chart-donut-wrap">
      <svg width="120" height="120" viewBox="0 0 120 120" role="img" aria-label={title || "Donut chart"}>
        <circle cx="60" cy="60" r={r} fill="none" stroke="var(--line)" strokeWidth="14" />
        {total > 0 && segments.map((seg) => {
          const val = Number(seg.value) || 0;
          if (val <= 0) return null;
          const dash = (val / total) * c;
          const el = (
            <circle
              key={seg.label}
              cx="60"
              cy="60"
              r={r}
              fill="none"
              stroke={seg.color}
              strokeWidth="14"
              strokeDasharray={`${dash} ${c - dash}`}
              strokeDashoffset={-offset}
              transform="rotate(-90 60 60)"
            />
          );
          offset += dash;
          return el;
        })}
        <text x="60" y="57" textAnchor="middle" fill="var(--ink)" fontSize="18" fontWeight="700">
          {centerValue ?? total}
        </text>
        {centerLabel && (
          <text x="60" y="74" textAnchor="middle" fill="var(--muted)" fontSize="10">
            {centerLabel}
          </text>
        )}
      </svg>
      <ul className="chart-legend">
        {segments.map((seg) => (
          <li key={seg.label}>
            <span className="legend-dot" style={{ background: seg.color }} aria-hidden="true" />
            <span className="legend-name">{seg.label}</span>
              {!hideLegendValues && <span className="legend-val mono">{seg.value}</span>}
          </li>
        ))}
      </ul>
    </div>
  );
}

export function RingGauge({ value, max = 100, label, sublabel, color = "var(--steel)" }) {
  const num = Number(value);
  const valid = Number.isFinite(num);
  const pct = valid ? Math.max(0, Math.min(100, (num / max) * 100)) : 0;
  const r = 34;
  const c = 2 * Math.PI * r;
  const dash = (pct / 100) * c;

  return (
    <div className="ring-gauge">
      <svg width="88" height="88" viewBox="0 0 88 88" role="img" aria-label={`${label}: ${valid ? Math.round(pct) + "%" : "N/A"}`}>
        <circle cx="44" cy="44" r={r} fill="none" stroke="var(--line)" strokeWidth="8" />
        <circle
          cx="44"
          cy="44"
          r={r}
          fill="none"
          stroke={color}
          strokeWidth="8"
          strokeLinecap="round"
          strokeDasharray={`${dash} ${c - dash}`}
          transform="rotate(-90 44 44)"
        />
        <text x="44" y="48" textAnchor="middle" fill="var(--ink)" fontSize="15" fontWeight="700">
          {valid ? `${Math.round(pct)}%` : "–"}
        </text>
      </svg>
      <div className="ring-label">{label}</div>
      {sublabel && <div className="ring-sublabel muted small">{sublabel}</div>}
    </div>
  );
}

export function SimpleBarChart({ items, height = 160, unit = "", title }) {
  const maxVal = Math.max(1, ...items.map((i) => Number(i.value) || 0));
  const width = Math.max(220, items.length * 64);
  const chartH = height - 38;

  return (
    <div className="svg-chart-scroll">
      <svg
        width="100%"
        height={height}
        viewBox={`0 0 ${width} ${height}`}
        preserveAspectRatio="xMidYMid meet"
        role="img"
        aria-label={title || "Bar chart"}
      >
        {items.map((item, idx) => {
          const val = Number(item.value) || 0;
          const barH = Math.max(2, (val / maxVal) * (chartH - 18));
          const slotW = width / items.length;
          const barW = Math.min(38, slotW * 0.55);
          const x = idx * slotW + (slotW - barW) / 2;
          const y = chartH - barH;
          return (
            <g key={item.label}>
              <rect x={x} y={y} width={barW} height={barH} rx="4" fill={item.color || "var(--steel)"} />
              <text x={x + barW / 2} y={y - 5} textAnchor="middle" fill="var(--ink)" fontSize="11" fontWeight="700">
                {item.displayValue ?? `${Math.round(val * 10) / 10}${unit}`}
              </text>
              <text x={x + barW / 2} y={height - 12} textAnchor="middle" fill="var(--muted)" fontSize="11">
                {item.label}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

export function GroupedBarChart({ categories, series, height = 170, title }) {
  const allVals = series.flatMap((s) => s.values.map((v) => Number(v) || 0));
  const maxVal = Math.max(1, ...allVals);
  const width = Math.max(240, categories.length * 80);
  const chartH = height - 42;

  return (
    <div>
      <div className="svg-chart-scroll">
        <svg
          width="100%"
          height={height}
          viewBox={`0 0 ${width} ${height}`}
          preserveAspectRatio="xMidYMid meet"
          role="img"
          aria-label={title || "Grouped bar chart"}
        >
          {categories.map((cat, cIdx) => {
            const slotW = width / categories.length;
            const groupW = Math.min(54, slotW * 0.7);
            const barW = Math.max(8, groupW / series.length - 2);
            const startX = cIdx * slotW + (slotW - (barW + 2) * series.length) / 2;
            return (
              <g key={cat}>
                {series.map((s, sIdx) => {
                  const val = Number(s.values[cIdx]) || 0;
                  const barH = Math.max(2, (val / maxVal) * (chartH - 18));
                  const x = startX + sIdx * (barW + 2);
                  const y = chartH - barH;
                  return (
                    <g key={s.name}>
                      <rect x={x} y={y} width={barW} height={barH} rx="3" fill={s.color} />
                      <text x={x + barW / 2} y={y - 4} textAnchor="middle" fill="var(--muted)" fontSize="10">
                        {Math.round(val)}
                      </text>
                    </g>
                  );
                })}
                <text x={cIdx * slotW + slotW / 2} y={height - 14} textAnchor="middle" fill="var(--muted)" fontSize="11">
                  {cat}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
      <div className="chart-inline-legend">
        {series.map((s) => (
          <span key={s.name} className="legend-inline-item">
            <span className="legend-dot" style={{ background: s.color }} aria-hidden="true" />
            <span>{s.name}</span>
          </span>
        ))}
      </div>
    </div>
  );
}

export function HorizontalStackedBars({ rows, title }) {
  return (
    <div className="hstacked-list" role="region" aria-label={title || "Breakdown bars"}>
      {rows.map((row) => {
        const total = row.parts.reduce((sum, p) => sum + (Number(p.value) || 0), 0);
        return (
          <div key={row.label} className="hstacked-row">
            <div className="hstacked-head">
              <span>{row.label}</span>
              <span className="muted small mono">{row.totalLabel ?? total}</span>
            </div>
            <div className="hstacked-track" aria-hidden="true">
              {total > 0 && row.parts.map((part) => {
                const pct = ((Number(part.value) || 0) / total) * 100;
                if (pct <= 0) return null;
                return (
                  <span
                    key={part.name}
                    style={{ width: `${pct}%`, background: part.color }}
                    title={`${part.name}: ${part.value}`}
                  />
                );
              })}
            </div>
          </div>
        );
      })}
    </div>
  );
}
