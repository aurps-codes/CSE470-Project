import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import PageLayout from "../components/PageLayout";
import PostCard from "../components/PostCard";
import StatBox from "../components/StatBox";
import * as dashboardService from "../services/dashboardService";
import { styles } from "../styles/theme";

export default function StudentDashboardPage() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [parentEmail, setParentEmail] = useState("");
  const [parentMessage, setParentMessage] = useState("");
  const [parentError, setParentError] = useState("");

  const loadDashboard = useCallback(() => {
    dashboardService
      .getStudentDashboard()
      .then(setData)
      .catch((err) => setError(err.message));
  }, []);

  useEffect(loadDashboard, [loadDashboard]);

  async function handleLinkParent(event) {
    event.preventDefault();
    setParentMessage("");
    setParentError("");
    if (!parentEmail.trim()) {
      setParentError("Enter your parent's email first.");
      return;
    }
    try {
      const result = await dashboardService.linkParent(parentEmail.trim());
      setParentMessage(result.message);
      setParentEmail("");
      loadDashboard();
    } catch (err) {
      setParentError(err.message);
    }
  }

  async function handleUnlinkParent(parentId) {
    setParentMessage("");
    setParentError("");
    try {
      await dashboardService.unlinkParent(parentId);
      loadDashboard();
    } catch (err) {
      setParentError(err.message);
    }
  }

  if (error) {
    return (
      <PageLayout>
        <div style={styles.errorBox}>{error}</div>
      </PageLayout>
    );
  }
  if (!data) {
    return (
      <PageLayout>
        <p style={styles.centerText}>Loading...</p>
      </PageLayout>
    );
  }

  return (
    <PageLayout>
      <div style={styles.panel}>
        <h2 style={styles.panelTitle}>Student Dashboard</h2>
        <p style={styles.mutedText}>Welcome, {data.full_name}.</p>
        <div style={styles.statRow}>
          <StatBox label="My tuition requests" value={data.stats.my_requests} />
          <StatBox label="Linked parents" value={data.stats.linked_parents} />
        </div>
        <div style={styles.menuColumn}>
          <Link to="/posts/new" style={styles.menuLink}>
            Create a Tuition Request
          </Link>
          <Link to="/my-posts" style={styles.menuLink}>
            My Posts
          </Link>
          <Link to="/posts" style={styles.menuLink}>
            Browse All Posts
          </Link>
        </div>
      </div>

      <div style={styles.panel}>
        <h2 style={styles.panelTitle}>My Recent Requests</h2>
        {data.my_recent_requests.length === 0 ? (
          <p style={styles.mutedText}>You have not posted a tuition request yet.</p>
        ) : (
          data.my_recent_requests.map((post) => <PostCard key={post.id} post={post} />)
        )}
      </div>

      <div style={styles.panel}>
        <h2 style={styles.panelTitle}>Teacher Offers For You</h2>
        <p style={styles.mutedText}>Offers for the subjects you asked for (or the newest offers).</p>
        {data.matching_offers.length === 0 ? (
          <p style={styles.mutedText}>No teacher offers yet.</p>
        ) : (
          data.matching_offers.map((post) => <PostCard key={post.id} post={post} />)
        )}
      </div>

      <div style={styles.panel}>
        <h2 style={styles.panelTitle}>My Parents</h2>
        <p style={styles.mutedText}>
          A linked parent can see your requests on their dashboard. Your parent needs a parent
          account first.
        </p>

        {parentMessage && <div style={styles.successBox}>{parentMessage}</div>}
        {parentError && <div style={styles.errorBox}>{parentError}</div>}

        <form style={styles.inlineForm} onSubmit={handleLinkParent}>
          <input
            type="email"
            style={styles.input}
            placeholder="Parent's email"
            value={parentEmail}
            onChange={(event) => {
              setParentEmail(event.target.value);
              setParentError("");
            }}
          />
          <button type="submit" style={{ ...styles.smallButton, background: "#4f46e5" }}>
            Link
          </button>
        </form>

        {data.parents.length === 0 ? (
          <p style={styles.mutedText}>No parents linked yet.</p>
        ) : (
          data.parents.map((parent) => (
            <div key={parent.id} style={styles.listRow}>
              <span>
                {parent.full_name} ({parent.email})
              </span>
              <button
                type="button"
                style={styles.linkButton}
                onClick={() => handleUnlinkParent(parent.id)}
              >
                Remove
              </button>
            </div>
          ))
        )}
      </div>
    </PageLayout>
  );
}
