import { useEffect, useState } from "react";
import DashboardLayout from "../components/dashboard/DashboardLayout";
import { EmptyState, ErrorBox, Panel, StatCard } from "../components/dashboard/Widgets";
import ReliabilityBadge from "../components/ReliabilityBadge";
import StarRating from "../components/StarRating";
import * as feedbackService from "../services/feedbackService";
import { formatDate } from "../utils/format";

const VIEWS = [
  { value: "needs_check", label: "Needs a check", icon: "shield", tone: "amber", hint: "Flagged or reported" },
  { value: "negative", label: "Negative", icon: "star", tone: "rose", hint: "1 or 2 stars" },
  { value: "hidden", label: "Hidden", icon: "x", tone: "slate", hint: "Removed by an admin" },
  { value: "all", label: "All reviews", icon: "list", tone: "indigo", hint: "Every teacher" },
];

const SENTENCE = { textTransform: "none" }; // badges are capitalised by the dashboard styles

// The admin monitors feedback quality (R14 / F14)
export default function AdminFeedbackPage() {
  const [view, setView] = useState("needs_check");
  const [teacher, setTeacher] = useState(null); // show only this teacher's reviews
  const [summary, setSummary] = useState(null);
  const [reviews, setReviews] = useState(null);
  const [error, setError] = useState("");
  const [reloadCount, setReloadCount] = useState(0); // add 1 to load everything again

  const teacherId = teacher ? teacher.teacher_id : "";

  useEffect(() => {
    let ignore = false; // stops a slow, old answer from overwriting a newer one
    Promise.all([feedbackService.getSummary(), feedbackService.getReviews(view, teacherId)])
      .then(([newSummary, newReviews]) => {
        if (ignore) return;
        setSummary(newSummary);
        setReviews(newReviews);
        setError("");
      })
      .catch((err) => {
        if (!ignore) setError(err.message);
      });
    return () => {
      ignore = true;
    };
  }, [view, teacherId, reloadCount]);

  function reload() {
    setReloadCount((count) => count + 1);
  }

  function showTeacher(row) {
    setTeacher(row);
    setView("all");
  }

  if (!summary) {
    return (
      <DashboardLayout title="Feedback">
        {error ? <ErrorBox message={error} onRetry={reload} /> : <p className="tn-row-sub">Loading...</p>}
      </DashboardLayout>
    );
  }

  return (
    <DashboardLayout title="Feedback" subtitle="Ratings of all teachers, and reviews that need a decision">
      {error && <div className="tn-alert is-error">{error}</div>}

      <div className="tn-stats">
        {VIEWS.map((item) => (
          <button
            key={item.value}
            type="button"
            className={"tn-stat-button" + (view === item.value ? " is-active" : "")}
            onClick={() => setView(item.value)}
          >
            <StatCard icon={item.icon} tone={item.tone} label={item.label} value={summary.counts[item.value]} hint={item.hint} />
          </button>
        ))}
      </div>

      <div className="tn-grid">
        <Panel
          className="tn-span-8"
          title={VIEWS.find((item) => item.value === view).label + (teacher ? `: ${teacher.teacher_name}` : "")}
          subtitle="Only you can see the student's name. Do not share it with the teacher."
          action={
            teacher && (
              <button type="button" className="tn-link" onClick={() => setTeacher(null)}>
                Show all teachers
              </button>
            )
          }
        >
          {reviews.length === 0 ? (
            <EmptyState icon="check" title="Nothing here" text="There are no reviews in this list." />
          ) : (
            <div className="tn-list">
              {reviews.map((review) => (
                // The key makes the row start fresh after a decision or an edit
                <ReviewRow key={review.id + review.updated_at + review.checked_at} review={review} onChange={reload} />
              ))}
            </div>
          )}
        </Panel>

        <div className="tn-span-4 tn-stack">
          <AverageCard summary={summary} />
        </div>

        <Panel className="tn-span-12" title="Teachers" subtitle="Lowest average first. Click a name to see the reviews.">
          <TeacherTable teachers={summary.teachers} onSelect={showTeacher} />
        </Panel>
      </div>
    </DashboardLayout>
  );
}

function AverageCard({ summary }) {
  const biggest = Math.max(1, ...summary.star_counts.map((row) => row.count));
  return (
    <Panel title="Average of all ratings">
      <div style={{ display: "flex", alignItems: "center", gap: 14, marginBottom: 14 }}>
        <div style={{ fontSize: 40, fontWeight: 800, lineHeight: 1 }}>
          {summary.average_rating === null ? "–" : summary.average_rating.toFixed(1)}
        </div>
        <StarRating value={summary.average_rating || 0} size={20} />
      </div>
      {summary.star_counts.map((row) => (
        <div key={row.stars} className="tn-hbar">
          <div className="tn-hbar-top">
            <span>
              {row.stars} star{row.stars === 1 ? "" : "s"}
            </span>
            <span className="tn-row-sub" style={{ marginTop: 0 }}>
              {row.count}
            </span>
          </div>
          <div className="tn-hbar-track">
            <div className="tn-hbar-fill" style={{ width: `${(row.count / biggest) * 100}%`, background: "#f59e0b" }} />
          </div>
        </div>
      ))}
    </Panel>
  );
}

function TeacherTable({ teachers, onSelect }) {
  if (teachers.length === 0) {
    return <EmptyState icon="star" title="No reviews yet" text="Teachers appear here after their first review." />;
  }
  return (
    <div style={{ overflowX: "auto" }}>
      <table className="tn-table">
        <thead>
          <tr>
            <th>Teacher</th>
            <th className="is-number">Average</th>
            <th className="is-number">Reviews</th>
            <th className="is-number">Negative</th>
            <th className="is-number">To check</th>
            <th className="is-number">Hidden</th>
            <th>Reliability</th>
          </tr>
        </thead>
        <tbody>
          {teachers.map((row) => (
            <tr key={row.teacher_id}>
              <td>
                <button type="button" className="tn-link" onClick={() => onSelect(row)}>
                  {row.teacher_name}
                </button>{" "}
                {row.low_average && (
                  <span className="tn-badge is-rejected" style={SENTENCE}>
                    Low average
                  </span>
                )}
              </td>
              <td className="is-number">{row.average_rating === null ? "–" : row.average_rating.toFixed(1)}</td>
              <td className="is-number">{row.review_count}</td>
              <td className="is-number">{row.negative_count}</td>
              <td className="is-number">{row.needs_check_count}</td>
              <td className="is-number">{row.hidden_count}</td>
              <td>
                <ReliabilityBadge reliability={row.reliability} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ReviewRow({ review, onChange }) {
  const [hiding, setHiding] = useState(false); // true while the admin writes the reason
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function decide(action) {
    setError("");
    setBusy(true);
    try {
      await feedbackService.decide(review, action, reason.trim() || null);
      onChange();
    } catch (err) {
      setError(err.message);
    }
    setBusy(false);
  }

  function handleHide(event) {
    event.preventDefault();
    decide("hide");
  }

  return (
    <div className="tn-row" style={{ alignItems: "flex-start" }}>
      <div className="tn-row-main">
        <div style={{ display: "flex", justifyContent: "space-between", gap: 8, flexWrap: "wrap" }}>
          <span>
            <strong>{review.student_name}</strong> about <strong>{review.teacher_name}</strong>
          </span>
          <span className="tn-row-sub" style={{ marginTop: 0 }}>
            {formatDate(review.created_at)}
            {review.updated_at && ` (edited ${formatDate(review.updated_at)})`}
          </span>
        </div>
        <StarRating value={review.rating} />
        {review.comment && <p style={{ margin: "6px 0", whiteSpace: "pre-wrap" }}>{review.comment}</p>}

        <div style={{ display: "flex", gap: 6, flexWrap: "wrap", margin: "6px 0" }}>
          {review.flags.map((flag) => (
            <span key={flag} className="tn-badge is-pending" style={SENTENCE}>
              {flag}
            </span>
          ))}
          {review.is_hidden && (
            <span className="tn-badge is-rejected" style={SENTENCE}>
              Hidden: {review.hidden_reason}
            </span>
          )}
          {!review.is_hidden && review.checked_at && !review.needs_check && (
            <span className="tn-badge is-approved" style={SENTENCE}>
              Checked and kept
            </span>
          )}
        </div>

        {review.reports.map((report) => (
          <div key={report.created_at + report.reporter_name} className="tn-row-sub">
            Reported by {report.reporter_name} ({report.reporter_role}): {report.reason}
            {report.details && ` – "${report.details}"`} · {report.status}
          </div>
        ))}
        {review.history.map((old) => (
          <div key={old.replaced_at} className="tn-row-sub">
            Before the edit on {formatDate(old.replaced_at)}: {old.rating} star{old.rating === 1 ? "" : "s"}
            {old.comment && ` – "${old.comment}"`}
          </div>
        ))}

        {error && <div className="tn-alert is-error" style={{ marginTop: 8 }}>{error}</div>}

        {hiding ? (
          <form onSubmit={handleHide} style={{ display: "flex", gap: 10, marginTop: 8, flexWrap: "wrap" }}>
            <input
              className="tn-input"
              style={{ flex: 1, minWidth: 200 }}
              placeholder="Reason (the student will see it)"
              maxLength={300}
              value={reason}
              onChange={(event) => setReason(event.target.value)}
              required
            />
            <button type="submit" className="tn-button is-primary" disabled={busy}>
              Hide review
            </button>
            <button type="button" className="tn-button is-ghost" onClick={() => setHiding(false)}>
              Cancel
            </button>
          </form>
        ) : (
          <div style={{ display: "flex", gap: 10, marginTop: 8 }}>
            {(review.needs_check || review.is_hidden) && (
              <button type="button" className="tn-button is-ghost" disabled={busy} onClick={() => decide("keep")}>
                {review.is_hidden ? "Show again" : "Keep"}
              </button>
            )}
            {!review.is_hidden && (
              <button type="button" className="tn-button is-ghost" style={{ color: "var(--tn-bad)" }} onClick={() => setHiding(true)}>
                Hide...
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
