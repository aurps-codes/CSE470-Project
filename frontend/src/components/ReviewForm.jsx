import { useState } from "react";
import * as reviewService from "../services/reviewService";
import StarRating from "./StarRating";

const LABELS = ["", "Poor", "Fair", "Good", "Very good", "Excellent"];

// A student writes, edits or deletes their review of one teacher (F10).
// myReview is the student's saved review, or null. onChange reloads the page data.
// easyToGuess is true when the teacher has so few students that they may guess who wrote it.
export default function ReviewForm({ teacherId, myReview, easyToGuess, onChange }) {
  const [editing, setEditing] = useState(myReview === null);
  const [rating, setRating] = useState(myReview ? myReview.rating : 0);
  const [comment, setComment] = useState(myReview && myReview.comment ? myReview.comment : "");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    if (rating === 0) {
      setError("Please choose 1 to 5 stars.");
      return;
    }

    setBusy(true);
    try {
      const text = comment.trim() || null;
      if (myReview) {
        await reviewService.updateReview(myReview.id, rating, text);
      } else {
        await reviewService.createReview(teacherId, rating, text);
      }
      setEditing(false);
      await onChange();
    } catch (err) {
      setError(err.message);
    }
    setBusy(false);
  }

  async function handleDelete() {
    if (!window.confirm("Delete your review?")) return;
    setError("");
    try {
      await reviewService.deleteReview(myReview.id);
      await onChange();
    } catch (err) {
      setError(err.message);
    }
  }

  // The admin removed the review, so it cannot be edited or deleted
  if (myReview && myReview.is_hidden) {
    return (
      <div className="tn-alert is-error">
        <strong>The admin has removed your review.</strong> Reason: {myReview.hidden_reason}
        <br />
        If you think this is a mistake, please write to Help &amp; support.
      </div>
    );
  }

  // Saved review, not being edited
  if (myReview && !editing) {
    return (
      <div style={{ background: "var(--tn-primary-soft)", borderRadius: 12, padding: 14 }}>
        {error && <div className="tn-alert is-error">{error}</div>}
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
          <div>
            <strong>Your review</strong>{" "}
            <StarRating value={myReview.rating} />
          </div>
          <div style={{ display: "flex", gap: 12 }}>
            <button type="button" className="tn-link" onClick={() => setEditing(true)}>
              Edit
            </button>
            <button type="button" className="tn-link" style={{ color: "var(--tn-bad)" }} onClick={handleDelete}>
              Delete
            </button>
          </div>
        </div>
        {myReview.comment && <p style={{ margin: "8px 0 0", whiteSpace: "pre-wrap" }}>{myReview.comment}</p>}
      </div>
    );
  }

  return (
    <form onSubmit={handleSubmit}>
      {error && <div className="tn-alert is-error">{error}</div>}
      <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 10 }}>
        <StarRating value={rating} onChange={setRating} size={30} />
        <span className="tn-row-sub" style={{ marginTop: 0 }}>
          {rating ? LABELS[rating] : "Choose your rating"}
        </span>
      </div>
      <textarea
        className="tn-input"
        style={{ width: "100%", boxSizing: "border-box", marginBottom: 10 }}
        rows={3}
        maxLength={1000}
        placeholder="What was good, and what could be better? (optional)"
        value={comment}
        onChange={(event) => setComment(event.target.value)}
      />
      <p className="tn-row-sub" style={{ margin: "0 0 10px" }}>
        Your review is anonymous: the teacher, other students and parents see &quot;Anonymous student&quot; and the month.
        Only the admin can see your name, to stop fake reviews. Do not write your name or phone number.
      </p>
      {easyToGuess && (
        <p className="tn-row-sub" style={{ margin: "0 0 10px", color: "var(--tn-warn)" }}>
          This teacher has only a few students, so they may guess who wrote it. Leave out details that only you would know.
        </p>
      )}
      <div style={{ display: "flex", gap: 10 }}>
        <button type="submit" className="tn-button is-primary" disabled={busy}>
          {busy ? "Saving..." : myReview ? "Save changes" : "Post review"}
        </button>
        {myReview && (
          <button type="button" className="tn-button is-ghost" onClick={() => setEditing(false)}>
            Cancel
          </button>
        )}
      </div>
    </form>
  );
}