import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import PageLayout from "../components/PageLayout";
import PostCard from "../components/PostCard";
import StatBox from "../components/StatBox";
import * as dashboardService from "../services/dashboardService";
import { styles } from "../styles/theme";

export default function TeacherDashboardPage() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    dashboardService
      .getTeacherDashboard()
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
        <h2 style={styles.panelTitle}>Teacher Dashboard</h2>
        <p style={styles.mutedText}>Welcome, {data.full_name}.</p>
        <div style={styles.statRow}>
          <StatBox label="My teaching offers" value={data.stats.my_offers} />
          <StatBox label="Verified subjects" value={data.stats.verified_subjects} />
          <StatBox label="Pending verifications" value={data.stats.pending_verifications} />
          <StatBox label="Rejected verifications" value={data.stats.rejected_verifications} />
        </div>
        <div style={styles.menuColumn}>
          <Link to="/posts/new" style={styles.menuLink}>
            Create a Teaching Offer
          </Link>
          <Link to="/verify-course" style={styles.menuLink}>
            Verify a Course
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
        <h2 style={styles.panelTitle}>My Verified Subjects</h2>
        {data.verified_subjects.length === 0 ? (
          <p style={styles.mutedText}>
            No verified subjects yet. Verify a course to start posting teaching offers.
          </p>
        ) : (
          <p>{data.verified_subjects.join(", ")}</p>
        )}
      </div>

      <div style={styles.panel}>
        <h2 style={styles.panelTitle}>Student Requests For My Subjects</h2>
        {data.matching_requests.length === 0 ? (
          <p style={styles.mutedText}>No matching student requests right now.</p>
        ) : (
          data.matching_requests.map((post) => <PostCard key={post.id} post={post} />)
        )}
      </div>

      <div style={styles.panel}>
        <h2 style={styles.panelTitle}>My Recent Offers</h2>
        {data.my_recent_offers.length === 0 ? (
          <p style={styles.mutedText}>You have not posted a teaching offer yet.</p>
        ) : (
          data.my_recent_offers.map((post) => <PostCard key={post.id} post={post} />)
        )}
      </div>
    </PageLayout>
  );
}
