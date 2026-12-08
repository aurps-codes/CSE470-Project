import { useEffect, useState } from "react";
import PageLayout from "../components/PageLayout";
import PostCard from "../components/PostCard";
import StatBox from "../components/StatBox";
import * as dashboardService from "../services/dashboardService";
import { styles } from "../styles/theme";

export default function ParentDashboardPage() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    dashboardService
      .getParentDashboard()
      .then(setData)
      .catch((err) => setError(err.message));
  }, []);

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
        <h2 style={styles.panelTitle}>Parent Dashboard</h2>
        <p style={styles.mutedText}>Welcome, {data.full_name}.</p>
        <div style={styles.statRow}>
          <StatBox label="Linked children" value={data.children.length} />
        </div>
        {data.children.length === 0 && (
          <p style={styles.mutedText}>
            No children linked yet. Ask your child to log in as a student and add your email
            under "My Parents" on their dashboard.
          </p>
        )}
      </div>

      {data.children.map((child) => (
        <div key={child.id} style={styles.panel}>
          <h2 style={styles.panelTitle}>{child.full_name}</h2>
          <p style={styles.mutedText}>{child.email}</p>
          <div style={styles.statRow}>
            <StatBox label="Tuition requests" value={child.total_requests} />
          </div>
          {child.recent_requests.length === 0 ? (
            <p style={styles.mutedText}>No tuition requests yet.</p>
          ) : (
            child.recent_requests.map((post) => <PostCard key={post.id} post={post} />)
          )}
        </div>
      ))}
    </PageLayout>
  );
}
