const COLORS = { Excellent: "is-approved", Good: "is-approved", Fair: "is-pending", Low: "is-rejected" };

// "Reliability 90 · Excellent" (F16). reliability comes from the backend
export default function ReliabilityBadge({ reliability }) {
  return (
    <span
      className={"tn-badge " + COLORS[reliability.label]}
      style={{ textTransform: "none", whiteSpace: "nowrap" }}
      title={`Last ${reliability.days} days: ${reliability.late_cancellations} late cancellation(s), ${reliability.no_shows} missed class(es)`}
    >
      Reliability {reliability.score} · {reliability.label}
    </span>
  );
}
