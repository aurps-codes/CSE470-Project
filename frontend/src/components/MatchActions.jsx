import { useState } from "react";
import { useAuth } from "../context/AuthContext";
import * as postService from "../services/postService";
import { styles } from "../styles/theme";

// The matching part of a post (F6): apply / accept / decline buttons and the current state.
// onChange receives the updated post after a successful action.
export default function MatchActions({ post, onChange }) {
  const { user } = useAuth();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const isOffer = post.post_type === "teacher";
  const isMine = post.author_id === user.id;
  const canApply = isOffer && user.role === "student" && post.status === "open" && !post.my_status;
  const canAnswerApplication = isOffer && isMine && post.status === "pending";
  const canAnswerRequest =
    !isOffer && user.role === "teacher" && post.status === "open" && !post.my_status;

  let message = "";
  if (post.my_status === "rejected") {
    message = isOffer ? "The teacher declined your request." : "You declined this request.";
  } else if (post.my_status === "accepted") {
    message = "Matched with " + post.matched_name + " (" + post.matched_email + ")";
  } else if (post.my_status === "pending") {
    message = isMine
      ? post.matched_name + " has applied to this offer."
      : "Request sent. Waiting for the teacher's answer.";
  } else if (post.status === "accepted") {
    message = "Already matched.";
  } else if (post.status === "pending") {
    message = "Another student has applied. Waiting for the teacher's answer.";
  }

  async function run(action, question) {
    if (!window.confirm(question)) {
      return;
    }
    setBusy(true);
    setError("");
    try {
      onChange(await action(post.id));
    } catch (err) {
      setError(err.message);
    }
    setBusy(false);
  }

  function button(label, action, question, extraStyle) {
    return (
      <button
        type="button"
        style={{ ...styles.smallButton, ...extraStyle }}
        disabled={busy}
        onClick={() => run(action, question)}
      >
        {label}
      </button>
    );
  }

  if (!message && !canApply && !canAnswerRequest) {
    return null;
  }

  return (
    <div style={styles.matchArea}>
      {error && <div style={styles.errorBox}>{error}</div>}
      <div style={styles.matchRow}>
        {message && <span style={styles.matchText}>{message}</span>}
        {canApply &&
          button("Apply", postService.applyToPost, "Send a request to " + post.author_name + "?", styles.primarySmall)}
        {(canAnswerApplication || canAnswerRequest) && (
          <>
            {button("Accept", postService.acceptPost, "Accept this request?", styles.acceptButton)}
            {button("Decline", postService.declinePost, "Decline this request?", styles.dangerButton)}
          </>
        )}
      </div>
    </div>
  );
}
