import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import * as postService from "../services/postService";
import { styles } from "../styles/theme";
import PostCard from "./PostCard";

const TABS = [
  { value: "", label: "All" },
  { value: "student", label: "Student requests" },
  { value: "teacher", label: "Teacher offers" },
];

// The list of latest posts with All / Student requests / Teacher offers tabs.
// Used on the "All posts" page (with "Load more"). filters come from that page (F6).
export default function PostFeed({ pageSize, allowLoadMore = false, filters }) {
  const { user } = useAuth();
  const [postType, setPostType] = useState("");
  const [posts, setPosts] = useState([]);
  const [hasMore, setHasMore] = useState(false);
  const [loadedKey, setLoadedKey] = useState(null); // which tab and filters the shown posts belong to
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState("");
  const [matchedName, setMatchedName] = useState(""); // set right after this user accepts a post

  const key = JSON.stringify([postType, filters]);

  // Load the first page again whenever the tab or the filters change
  useEffect(() => {
    let ignore = false; // stops an old, slow answer from replacing a newer one

    postService
      .getPosts(postType, 0, pageSize, filters)
      .then((data) => {
        if (ignore) return;
        setPosts(data);
        setHasMore(data.length === pageSize);
        setLoadedKey(key);
        setError("");
      })
      .catch((err) => {
        if (ignore) return;
        setError(err.message);
        setLoadedKey(key);
      });

    return () => {
      ignore = true;
    };
  }, [postType, pageSize, filters, key]);

  async function handleLoadMore() {
    setLoadingMore(true);
    try {
      const data = await postService.getPosts(postType, posts.length, pageSize, filters);
      setPosts([...posts, ...data]);
      setHasMore(data.length === pageSize);
    } catch (err) {
      setError(err.message);
    }
    setLoadingMore(false);
  }

  async function handleDelete(post) {
    if (!window.confirm('Delete the post "' + post.title + '"?')) {
      return;
    }
    try {
      await postService.deletePost(post.id);
      setPosts(posts.filter((item) => item.id !== post.id));
      setError("");
    } catch (err) {
      setError(err.message);
    }
  }

  function handleChange(changed) {
    if (changed.status === "accepted") {
      // Matched posts leave the public list at once
      setMatchedName(changed.matched_name);
      setPosts((current) => current.filter((item) => item.id !== changed.id));
      return;
    }
    setPosts((current) => current.map((item) => (item.id === changed.id ? changed : item)));
  }

  const loading = loadedKey !== key;

  return (
    <div>
      <div style={styles.tabRow}>
        {TABS.map((tab) => (
          <button
            key={tab.value}
            type="button"
            style={{
              ...styles.roleButton,
              textTransform: "none",
              ...(postType === tab.value ? styles.roleButtonActive : {}),
            }}
            onClick={() => setPostType(tab.value)}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {matchedName && (
        <div style={styles.successBox}>
          Matched with {matchedName}.{" "}
          <Link to="/matched" style={styles.link}>
            See Matched Tuitions
          </Link>
        </div>
      )}
      {error && <div style={styles.errorBox}>{error}</div>}
      {loading && !error && <p style={styles.mutedText}>Loading...</p>}
      {!loading && !error && posts.length === 0 && (
        <p style={styles.mutedText}>No posts found.</p>
      )}

      {!loading &&
        posts.map((post) => (
          <PostCard
            key={post.id}
            post={post}
            onChange={handleChange}
            onDelete={post.author_id === user.id ? handleDelete : undefined}
          />
        ))}

      {!loading && allowLoadMore && hasMore && (
        <button
          type="button"
          style={{ ...styles.linkButton, display: "block", margin: "0 auto" }}
          disabled={loadingMore}
          onClick={handleLoadMore}
        >
          {loadingMore ? "Loading..." : "Load more"}
        </button>
      )}
    </div>
  );
}
