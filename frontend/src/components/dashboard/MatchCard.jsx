import { useState } from "react";
import * as dashboardService from "../../services/dashboardService";
import { formatTaka, timeAgo } from "../../utils/format";
import Icon from "./Icon";

// A circle that fills up to the match score (0-100)
function ScoreRing({ score }) {
  const radius = 20;
  const circumference = 2 * Math.PI * radius;
  const color = score >= 75 ? "#15803d" : score >= 50 ? "#4f46e5" : "#92400e";

  return (
    <div className="tn-ring" title={`Match score: ${score} out of 100`}>
      <svg viewBox="0 0 48 48" width="48" height="48">
        <circle cx="24" cy="24" r={radius} fill="none" stroke="#eef0f5" strokeWidth="5" />
        <circle
          cx="24"
          cy="24"
          r={radius}
          fill="none"
          stroke={color}
          strokeWidth="5"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={circumference * (1 - score / 100)}
          transform="rotate(-90 24 24)"
        />
      </svg>
      <span className="tn-ring-value">{score}%</span>
    </div>
  );
}

// One suggested post on a dashboard.
// match = { post, score, reasons, is_saved }. canSave hides the button (e.g. for parents).
// onChange is called after saving / unsaving so the dashboard can refresh its numbers.
export default function MatchCard({ match, canSave = true, onChange }) {
  const { post, score, reasons } = match;
  const [saved, setSaved] = useState(match.is_saved);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const isOffer = post.post_type === "teacher";

  async function toggleSave() {
    setBusy(true);
    setError("");
    try {
      if (saved) {
        await dashboardService.unsavePost(post.id);
      } else {
        await dashboardService.savePost(post.id);
      }
      setSaved(!saved);
      if (onChange) onChange();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <article className="tn-match">
      <div className="tn-match-top">
        {score !== null && score !== undefined ? (
          <ScoreRing score={score} />
        ) : (
          <div className="tn-avatar">{post.author_name[0]}</div>
        )}
        <div style={{ minWidth: 0 }}>
          <h3 className="tn-match-title">{post.title}</h3>
          <div className="tn-match-meta">
            {post.author_name} · {timeAgo(post.created_at)}
          </div>
        </div>
      </div>

      <div className="tn-match-facts">
        <span>
          Subject <strong>{post.subject}</strong>
        </span>
        <span>
          Level <strong>{post.class_level}</strong>
        </span>
        <span>
          Classes{" "}
          <strong>
            {post.number_of_classes} · {post.classes_per_week}/wk
          </strong>
        </span>
        <span>
          Time <strong>{post.preferred_time}</strong>
        </span>
        <span style={{ gridColumn: "span 2" }}>
          Days <strong>{post.preferred_days.join(", ")}</strong>
        </span>
        {isOffer && post.qualification && (
          <span style={{ gridColumn: "span 2" }}>
            Tutor{" "}
            <strong>
              {post.qualification}
              {post.experience_years !== null ? ` · ${post.experience_years} yrs experience` : ""}
            </strong>
          </span>
        )}
      </div>

      {reasons.length > 0 && (
        <div className="tn-chips">
          {reasons.map((reason) => (
            <span key={reason} className={"tn-chip" + (score ? " is-good" : "")}>
              {reason}
            </span>
          ))}
        </div>
      )}

      {error && <div className="tn-alert is-error">{error}</div>}

      <div className="tn-match-foot">
        <div>
          <div className="tn-price">{formatTaka(post.honorarium)}</div>
          <div className="tn-row-sub">{isOffer ? "Course fee" : "Student budget"}</div>
        </div>
        {canSave && (
          <button
            type="button"
            className={"tn-save" + (saved ? " is-saved" : "")}
            onClick={toggleSave}
            disabled={busy}
            aria-pressed={saved}
          >
            <Icon name="bookmark" size={15} />
            {saved ? "Saved" : "Save"}
          </button>
        )}
      </div>
    </article>
  );
}

// A one-line version of a post for "My recent requests" and "Saved" lists
export function PostRow({ post, end }) {
  return (
    <div className="tn-row">
      <div className="tn-stat-icon" style={{ width: 36, height: 36, background: "#eef2ff", color: "#4f46e5" }}>
        <Icon name="book" size={16} />
      </div>
      <div className="tn-row-main">
        <div className="tn-row-title">{post.title}</div>
        <div className="tn-row-sub">
          {post.subject} · {post.class_level} · {timeAgo(post.created_at)}
        </div>
      </div>
      <div className="tn-row-end">{end || <strong>{formatTaka(post.honorarium)}</strong>}</div>
    </div>
  );
}
