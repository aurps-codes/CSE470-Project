import { Link } from "react-router-dom";
import PageLayout from "../components/PageLayout";
import PostFeed from "../components/PostFeed";
import { useAuth } from "../context/AuthContext";
import { styles } from "../styles/theme";
import StudentDashboardPage from "./StudentDashboardPage";
import TeacherDashboardPage from "./TeacherDashboardPage";
import ParentDashboardPage from "./ParentDashboardPage";

// /dashboard shows the dashboard of the logged-in user's role (R3 / F3)
export default function DashboardPage() {
  const { user } = useAuth();

  if (user.role === "student") {
    return <StudentDashboardPage />;
  }
  if (user.role === "teacher") {
    return <TeacherDashboardPage />;
  }
  if (user.role === "parent") {
    return <ParentDashboardPage />;
  }
  return <AdminDashboard user={user} />;
}

// The admin keeps the simple menu for now
function AdminDashboard({ user }) {
  return (
    <PageLayout>
      <div style={styles.panel}>
        <h2 style={styles.panelTitle}>Admin Dashboard</h2>
        <p style={styles.mutedText}>Welcome, {user.full_name}.</p>
        <div style={styles.menuColumn}>
          <Link to="/admin/course-verifications" style={styles.menuLink}>
            Review Course Verifications
          </Link>
        </div>
      </div>

      <div style={styles.panel}>
        <div style={styles.requestTop}>
          <h2 style={{ ...styles.panelTitle, margin: 0 }}>Latest Posts</h2>
          <Link to="/posts" style={styles.link}>
            See all posts
          </Link>
        </div>
        <div style={{ height: "14px" }} />
        <PostFeed pageSize={5} />
      </div>
    </PageLayout>
  );
}
