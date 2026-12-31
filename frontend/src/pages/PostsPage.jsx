import { useState } from "react";
import { Link } from "react-router-dom";
import PageLayout from "../components/PageLayout";
import PostFeed from "../components/PostFeed";
import PostTabs from "../components/PostTabs";
import { styles } from "../styles/theme";

const NO_FILTERS = { subject: "", min_amount: "", max_amount: "", involved: false };

// Open posts from students (requests) and teachers (offers), newest first. Matched ones are not listed.
// Listings can be filtered by subject and by fee or budget (F6).
export default function PostsPage() {
  const [form, setForm] = useState(NO_FILTERS); // what is typed in the boxes
  const [filters, setFilters] = useState(NO_FILTERS); // what the list is filtered by

  function setField(name, value) {
    setForm({ ...form, [name]: value });
  }

  function handleSubmit(event) {
    event.preventDefault();
    setFilters(form);
  }

  function handleClear() {
    setForm(NO_FILTERS);
    setFilters(NO_FILTERS);
  }

  return (
    <PageLayout>
      <p style={styles.mutedText}>
        <Link to="/dashboard" style={styles.link}>
          &larr; Back to dashboard
        </Link>
      </p>

      <PostTabs />

      <div style={styles.panel}>
        <h2 style={styles.panelTitle}>All Posts</h2>

        <form onSubmit={handleSubmit}>
          <div style={styles.formGrid}>
            <label style={styles.formGroup}>
              <span style={styles.label}>Subject</span>
              <input
                style={styles.input}
                value={form.subject}
                maxLength={60}
                placeholder="e.g. Physics"
                onChange={(event) => setField("subject", event.target.value)}
              />
            </label>
            <label style={styles.formGroup}>
              <span style={styles.label}>Minimum fee / budget (&#2547;)</span>
              <input
                type="number"
                min="0"
                step="1"
                style={styles.input}
                value={form.min_amount}
                onChange={(event) => setField("min_amount", event.target.value)}
              />
            </label>
            <label style={styles.formGroup}>
              <span style={styles.label}>Maximum fee / budget (&#2547;)</span>
              <input
                type="number"
                min="0"
                step="1"
                style={styles.input}
                value={form.max_amount}
                onChange={(event) => setField("max_amount", event.target.value)}
              />
            </label>
          </div>
          <div style={styles.filterActions}>
            <button type="submit" style={{ ...styles.smallButton, ...styles.primarySmall }}>
              Filter
            </button>
            <button type="button" style={styles.linkButton} onClick={handleClear}>
              Clear
            </button>
            <label style={styles.checkLabel}>
              <input
                type="checkbox"
                checked={form.involved}
                onChange={(event) => {
                  // A tick box applies at once, without pressing Filter
                  setField("involved", event.target.checked);
                  setFilters({ ...filters, involved: event.target.checked });
                }}
              />
              Only my applications
            </label>
          </div>
        </form>

        <PostFeed pageSize={10} allowLoadMore filters={filters} />
      </div>
    </PageLayout>
  );
}
