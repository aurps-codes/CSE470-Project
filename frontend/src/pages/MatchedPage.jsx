import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import PageLayout from "../components/PageLayout";
import PostCard from "../components/PostCard";
import PostTabs from "../components/PostTabs";
import { useAuth } from "../context/AuthContext";
import * as postService from "../services/postService";
import { styles } from "../styles/theme";

// The tuitions where the logged-in user is the matched student or teacher (F6).
// Each card shows the post and the partner's name and email.
export default function MatchedPage() {
  const { user } = useAuth();
  const [posts, setPosts] = useState(null); // null means "still loading"
  const [error, setError] = useState("");
  const isTeacher = user.role === "teacher";

  useEffect(() => {
    postService
      .getMatchedPosts()
      .then((data) => setPosts(data))
      .catch((err) => setError(err.message));
  }, []);

  return (
    <PageLayout>
      <p style={styles.mutedText}>
        <Link to="/dashboard" style={styles.link}>
          &larr; Back to dashboard
        </Link>
      </p>

      <PostTabs />

      <div style={styles.panel}>
        <h2 style={styles.panelTitle}>Matched Tuitions</h2>
        <p style={styles.mutedText}>
          Use your partner's email to coordinate.{" "}
          <Link to="/schedule" style={styles.link}>
            {isTeacher ? "Schedule classes" : "My classes"}
          </Link>{" "}
          &middot;{" "}
          <Link to="/homework" style={styles.link}>
            {isTeacher ? "Send homework" : "Homework"}
          </Link>
        </p>

        {error && <div style={styles.errorBox}>{error}</div>}
        {posts === null && !error && <p style={styles.mutedText}>Loading...</p>}
        {posts !== null && posts.length === 0 && (
          <p style={styles.mutedText}>No matched tuitions yet.</p>
        )}

        {posts !== null && posts.map((post) => <PostCard key={post.id} post={post} />)}
      </div>
    </PageLayout>
  );
}
