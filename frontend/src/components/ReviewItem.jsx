import { useState } from "react";
import * as reviewService from "../services/reviewService";
import StarRating from "./StarRating";

const REASONS = [
  { value: "fake", label: "Fake review, this did not happen" },
  { value: "abusive", label: "Rude or abusive language" },
  { value: "personal_info", label: "Contains personal information" },
  { value: "wrong_teacher", label: "About another teacher" },
  { value: "other", label: "Something else" },
];

// One anonymous review with a "Report" button (F10)
export default function ReviewItem({ review, onChange }) {
  const [reporting, setReporting] = useState(false);

  return (
    <div className="tn-row" style={{ alignItems: "flex-start" }}>
      <div className="tn-row-main">
        <div style={{ display: "flex", justifyContent: "space-between", gap: 8, flexWrap: "wrap" }}>
          <strong>Anonymous student</strong>
          <span className="tn-row-sub" style={{ marginTop: 0 }}>
            {review.month}
          </span>
        </div>
        <StarRating value={review.rating} />
        {review.comment && <p style={{ margin: "6px 0 0", whiteSpace: "pre-wrap" }}>{review.comment}</p>}

        <div style={{ marginTop: 6 }}>
          {review.my_report === "open" && <span className="tn-row-sub">You reported this. The admin will check it.</span>}
          {review.my_report === "rejected" && <span className="tn-row-sub">You reported this. The admin decided to keep it.</span>}
          {review.my_report === null && !reporting && (
            <button type="button" className="tn-link" style={{ fontSize: 12 }} onClick={() => setReporting(true)}>
              Report this review
            </button>
          )}
        </div>
        {reporting && <ReportForm review={review} onClose={() => setReporting(false)} onChange={onChange} />}
      </div>
    </div>
  );
}

function ReportForm({ review, onClose, onChange }) {
  const [reason, setReason] = useState("fake");
  const [details, setDetails] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      await reviewService.reportReview(review.id, reason, details.trim() || null);
      onClose();
      onChange();
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} style={{ background: "var(--tn-bg)", borderRadius: 12, padding: 14, marginTop: 8 }}>
      {error && <div className="tn-alert is-error">{error}</div>}
      <label style={{ display: "block", fontWeight: 600, marginBottom: 4 }} htmlFor={"reason-" + review.id}>
        What is wrong with it?
      </label>
      <select
        id={"reason-" + review.id}
        className="tn-input tn-select"
        style={{ width: "100%", marginBottom: 10 }}
        value={reason}
        onChange={(event) => setReason(event.target.value)}
      >
        {REASONS.map((item) => (
          <option key={item.value} value={item.value}>
            {item.label}
          </option>
        ))}
      </select>
      <textarea
        className="tn-input"
        style={{ width: "100%", marginBottom: 10 }}
        rows={2}
        maxLength={500}
        placeholder="Anything that helps the admin to check it (optional)"
        value={details}
        onChange={(event) => setDetails(event.target.value)}
      />
      <p className="tn-row-sub" style={{ margin: "0 0 10px" }}>
        The review stays visible until the admin has decided. A low rating alone is not a reason to remove a review.
      </p>
      <div style={{ display: "flex", gap: 10 }}>
        <button type="submit" className="tn-button is-primary" disabled={busy}>
          {busy ? "Sending..." : "Send report"}
        </button>
        <button type="button" className="tn-button is-ghost" onClick={onClose}>
          Cancel
        </button>
      </div>
    </form>
  );
}
