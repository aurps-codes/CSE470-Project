import { Link } from "react-router-dom";
import { timeAgo } from "../../utils/format";
import Icon from "./Icon";

// Small building blocks shared by all four dashboards.

const TONES = {
  indigo: { background: "#eef2ff", color: "#4f46e5" },
  blue: { background: "#e0f0ff", color: "#1d6fd1" },
  green: { background: "#dcfce7", color: "#15803d" },
  amber: { background: "#fef3c7", color: "#92400e" },
  rose: { background: "#ffe4e6", color: "#be123c" },
  slate: { background: "#f1f5f9", color: "#475569" },
};

// One headline number, e.g. "3  Matching offers"
export function StatCard({ icon, label, value, hint, tone = "indigo" }) {
  return (
    <div className="tn-stat">
      <div className="tn-stat-icon" style={TONES[tone]}>
        <Icon name={icon} size={20} />
      </div>
      <div>
        <div className="tn-stat-value">{value}</div>
        <div className="tn-stat-label">{label}</div>
        {hint && <div className="tn-stat-hint">{hint}</div>}
      </div>
    </div>
  );
}

// A white card with a title and an optional link/button on the right
export function Panel({ title, subtitle, action, children, className = "", id }) {
  return (
    <section className={"tn-panel " + className} id={id}>
      {(title || action) && (
        <div className="tn-panel-head">
          <div>
            <h2 className="tn-panel-title">{title}</h2>
            {subtitle && <p className="tn-panel-subtitle">{subtitle}</p>}
          </div>
          {action}
        </div>
      )}
      {children}
    </section>
  );
}

export function EmptyState({ icon = "sparkle", title, text, action }) {
  return (
    <div className="tn-empty">
      <div className="tn-empty-icon">
        <Icon name={icon} size={20} />
      </div>
      <strong>{title}</strong>
      {text && <div>{text}</div>}
      {action && <div style={{ marginTop: 12 }}>{action}</div>}
    </div>
  );
}

export function StatusBadge({ status }) {
  return <span className={"tn-badge is-" + status}>{status}</span>;
}

// "Getting started" steps with a progress bar. `links` maps an item key to a page.
export function Checklist({ items, links }) {
  const done = items.filter((item) => item.done).length;
  const percent = Math.round((done / items.length) * 100);

  return (
    <>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 8, fontSize: 13 }}>
        <span style={{ color: "var(--tn-muted)" }}>
          {done} of {items.length} done
        </span>
        <strong>{percent}%</strong>
      </div>
      <div className="tn-progress" role="progressbar" aria-valuenow={percent} aria-valuemin={0} aria-valuemax={100}>
        <div className="tn-progress-fill" style={{ width: percent + "%" }} />
      </div>
      {items.map((item) => (
        <div key={item.key} className={"tn-check" + (item.done ? " is-done" : "")}>
          <span className="tn-check-box">{item.done && <Icon name="check" size={13} strokeWidth={3} />}</span>
          <span className="tn-check-label" style={{ flex: 1 }}>
            {item.label}
          </span>
          {!item.done &&
            links[item.key] &&
            (links[item.key].startsWith("#") ? (
              // a section on this same page
              <a href={links[item.key]} className="tn-link">
                Start
              </a>
            ) : (
              <Link to={links[item.key]} className="tn-link">
                Start
              </Link>
            ))}
        </div>
      ))}
    </>
  );
}

const ACTIVITY_LOOK = {
  post: { icon: "file", tone: "indigo" },
  parent: { icon: "users", tone: "blue" },
  verification: { icon: "shield", tone: "amber" },
  approved: { icon: "check", tone: "green" },
  rejected: { icon: "x", tone: "rose" },
};

// Timeline of the user's latest actions
export function ActivityFeed({ items }) {
  if (items.length === 0) {
    return <EmptyState icon="clock" title="No activity yet" text="Your actions will show up here." />;
  }
  return (
    <ul className="tn-timeline">
      {items.map((item, index) => {
        const look = ACTIVITY_LOOK[item.kind] || ACTIVITY_LOOK.post;
        return (
          <li key={index}>
            <span className="tn-timeline-dot" style={TONES[look.tone]}>
              <Icon name={look.icon} size={14} />
            </span>
            <div>
              <div style={{ fontWeight: 600 }}>{item.text}</div>
              <div className="tn-row-sub">{timeAgo(item.at)}</div>
            </div>
          </li>
        );
      })}
    </ul>
  );
}

// Planned features from the SRS that later sprints will connect to this dashboard
export function ComingSoon({ items }) {
  return (
    <div className="tn-soon-grid">
      {items.map((item) => (
        <div key={item.title} className="tn-soon">
          <div className="tn-stat-icon" style={{ ...TONES.slate, width: 36, height: 36 }}>
            <Icon name={item.icon} size={17} />
          </div>
          <div>
            <div className="tn-soon-title">
              {item.title} <span className="tn-badge is-neutral">{item.feature}</span>
            </div>
            <div className="tn-soon-text">{item.text}</div>
          </div>
        </div>
      ))}
    </div>
  );
}

// Grey placeholder blocks while the dashboard loads
export function DashboardSkeleton() {
  return (
    <>
      <div className="tn-stats">
        {[0, 1, 2, 3].map((n) => (
          <div key={n} className="tn-skeleton" style={{ height: 96 }} />
        ))}
      </div>
      <div className="tn-grid">
        <div className="tn-skeleton tn-span-8" style={{ height: 320 }} />
        <div className="tn-skeleton tn-span-4" style={{ height: 320 }} />
      </div>
    </>
  );
}

export function ErrorBox({ message, onRetry }) {
  return (
    <div className="tn-panel">
      <div className="tn-alert is-error">{message}</div>
      {onRetry && (
        <button type="button" className="tn-button is-ghost" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}
