import { useState } from "react";
import { formatShortDate, formatTaka } from "../../utils/format";

// Charts drawn with plain SVG (no chart library needed).

const WIDTH = 560;
const HEIGHT = 220;
const PAD = { top: 12, right: 8, bottom: 26, left: 30 };
const GAP = 2; // space between bars of the same week

// A round number just above the biggest value, so the axis reads 0, 5, 10 ...
function niceMax(value) {
  if (value <= 4) return 4;
  const step = Math.pow(10, Math.floor(Math.log10(value)));
  for (const multiple of [1, 2, 2.5, 5, 10]) {
    if (multiple * step >= value) return multiple * step;
  }
  return 10 * step;
}

// A bar with 4px rounded top corners, sitting on the baseline
function barPath(x, y, width, height) {
  if (height <= 0) return "";
  const r = Math.min(4, width / 2, height);
  return `M${x},${y + height} V${y + r} Q${x},${y} ${x + r},${y} H${x + width - r} Q${x + width},${y} ${x + width},${y + r} V${y + height} Z`;
}

// Vertical bar chart by week. series = [{ key, label, color }], rows = [{ start, [key]: number }].
// With two series the bars are grouped side by side and a legend is shown.
export function WeeklyBarChart({ rows, series, ariaLabel }) {
  const [hover, setHover] = useState(null);
  const [showTable, setShowTable] = useState(false);

  const maxValue = niceMax(Math.max(1, ...rows.flatMap((row) => series.map((s) => row[s.key]))));
  const plotWidth = WIDTH - PAD.left - PAD.right;
  const plotHeight = HEIGHT - PAD.top - PAD.bottom;
  const slot = plotWidth / rows.length;
  const groupWidth = Math.min(slot * 0.62, 44);
  const barWidth = (groupWidth - GAP * (series.length - 1)) / series.length;
  const y = (value) => PAD.top + plotHeight - (value / maxValue) * plotHeight;
  const ticks = [0, maxValue / 2, maxValue];

  const toolbar = (
    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
      {series.length > 1 ? (
        <div className="tn-legend">
          {series.map((s) => (
            <span key={s.key}>
              <span className="tn-legend-swatch" style={{ background: s.color }} />
              {s.label}
            </span>
          ))}
        </div>
      ) : (
        <span />
      )}
      <button type="button" className="tn-link" onClick={() => setShowTable(!showTable)}>
        {showTable ? "Show chart" : "Show table"}
      </button>
    </div>
  );

  if (showTable) {
    return (
      <div>
        {toolbar}
        <table className="tn-table">
          <thead>
            <tr>
              <th>Week starting</th>
              {series.map((s) => (
                <th key={s.key} className="is-number">
                  {s.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.start}>
                <td>{formatShortDate(row.start)}</td>
                {series.map((s) => (
                  <td key={s.key} className="is-number">
                    {row[s.key]}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }

  return (
    <div>
      {toolbar}
      <div className="tn-chart">
      <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label={ariaLabel} onMouseLeave={() => setHover(null)}>
        {ticks.map((tick) => (
          <g key={tick}>
            <line className="tn-chart-grid" x1={PAD.left} x2={WIDTH - PAD.right} y1={y(tick)} y2={y(tick)} />
            <text className="tn-chart-axis" x={PAD.left - 8} y={y(tick) + 4} textAnchor="end">
              {tick}
            </text>
          </g>
        ))}

        {rows.map((row, index) => {
          const groupX = PAD.left + slot * index + (slot - groupWidth) / 2;
          return (
            <g key={row.start}>
              {hover === index && (
                <rect x={PAD.left + slot * index} y={PAD.top} width={slot} height={plotHeight} fill="#4f46e5" opacity="0.05" />
              )}
              {series.map((s, seriesIndex) => {
                const value = row[s.key];
                const x = groupX + seriesIndex * (barWidth + GAP);
                return <path key={s.key} d={barPath(x, y(value), barWidth, y(0) - y(value))} fill={s.color} />;
              })}
              <text className="tn-chart-axis" x={PAD.left + slot * index + slot / 2} y={HEIGHT - 6} textAnchor="middle">
                {formatShortDate(row.start)}
              </text>
              {/* Invisible, full-height hover target (bigger than the bars, easier to hit) */}
              <rect
                x={PAD.left + slot * index}
                y={PAD.top}
                width={slot}
                height={plotHeight}
                fill="transparent"
                onMouseEnter={() => setHover(index)}
              />
            </g>
          );
        })}
      </svg>

      {hover !== null && (
        <div
          className="tn-tooltip"
          style={{
            left: `${((PAD.left + slot * hover + slot / 2) / WIDTH) * 100}%`,
            top: `${(y(Math.max(...series.map((s) => rows[hover][s.key]))) / HEIGHT) * 100}%`,
          }}
        >
          <div style={{ fontWeight: 700, marginBottom: 3 }}>Week of {formatShortDate(rows[hover].start)}</div>
          {series.map((s) => (
            <div key={s.key}>
              <span className="tn-legend-swatch" style={{ background: s.color }} />
              {s.label}: {rows[hover][s.key]}
            </div>
          ))}
        </div>
      )}
      </div>
    </div>
  );
}

// Horizontal bars, e.g. most requested subjects. rows = [{ label, value, hint, highlight }]
export function HorizontalBars({ rows, valueLabel }) {
  const max = Math.max(1, ...rows.map((row) => row.value));
  return (
    <div>
      {rows.map((row) => (
        <div key={row.label} className="tn-hbar" title={`${row.label}: ${row.value} ${valueLabel}`}>
          <div className="tn-hbar-top">
            <span style={{ fontWeight: 600 }}>
              {row.label} {row.highlight && <span className="tn-badge is-primary">{row.highlight}</span>}
            </span>
            <span style={{ color: "var(--tn-muted)" }}>
              <strong style={{ color: "var(--tn-text)" }}>{row.value}</strong>{" "}
              {row.value === 1 ? valueLabel.replace(/s$/, "") : valueLabel}
              {row.hint ? ` · ${row.hint}` : ""}
            </span>
          </div>
          <div className="tn-hbar-track">
            <div
              className={"tn-hbar-fill" + (row.highlight === undefined || row.highlight ? "" : " is-muted")}
              style={{ width: `${(row.value / max) * 100}%` }}
            />
          </div>
        </div>
      ))}
    </div>
  );
}

// Lowest - highest price for a subject, with dots for the average and for "your" average.
// insight = { subject, count, avg_honorarium, min_honorarium, max_honorarium, my_average }
export function PriceRange({ insight, othersLabel, mineLabel }) {
  const low = Math.min(insight.min_honorarium, insight.my_average ?? Infinity);
  const high = Math.max(insight.max_honorarium, insight.my_average ?? 0);
  const position = (value) => (high === low ? 50 : ((value - low) / (high - low)) * 100);

  return (
    <div className="tn-range">
      <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
        <strong>{insight.subject}</strong>
        <span className="tn-row-sub">
          {insight.count} {othersLabel}
        </span>
      </div>
      <div className="tn-range-track">
        <div
          className="tn-range-marker"
          style={{ left: position(insight.avg_honorarium) + "%", background: "#4f46e5" }}
          title={`Average: ${formatTaka(insight.avg_honorarium)}`}
        />
        {insight.my_average !== null && (
          <div
            className="tn-range-marker"
            style={{ left: position(insight.my_average) + "%", background: "#f47230" }}
            title={`${mineLabel}: ${formatTaka(insight.my_average)}`}
          />
        )}
      </div>
      <div className="tn-range-labels">
        <span>{formatTaka(low)}</span>
        <span>
          <span className="tn-legend-swatch" style={{ background: "#4f46e5" }} />
          Avg {formatTaka(insight.avg_honorarium)}
          {insight.my_average !== null && (
            <>
              {"  "}
              <span className="tn-legend-swatch" style={{ background: "#f47230", marginLeft: 10 }} />
              {mineLabel} {formatTaka(insight.my_average)}
            </>
          )}
        </span>
        <span>{formatTaka(high)}</span>
      </div>
    </div>
  );
}
