import { useState } from "react";
import { Link } from "react-router-dom";
import { PriceRange } from "../components/dashboard/Charts";
import DashboardLayout from "../components/dashboard/DashboardLayout";
import Icon from "../components/dashboard/Icon";
import MatchCard, { PostRow } from "../components/dashboard/MatchCard";
import {
  ActivityFeed,
  Checklist,
  ComingSoon,
  DashboardSkeleton,
  EmptyState,
  ErrorBox,
  Panel,
  StatCard,
} from "../components/dashboard/Widgets";
import useDashboard from "../hooks/useDashboard";
import * as dashboardService from "../services/dashboardService";
import { formatDate, initials } from "../utils/format";

const CHECKLIST_LINKS = {
  post_request: "/posts/new",
  save_offer: "/posts",
  link_parent: "#parents",
};

const COMING_SOON = [
  { title: "Free trial class", feature: "F8", icon: "sparkle", text: "Request a demo class before you commit." },
  { title: "My classes", feature: "F18", icon: "calendar", text: "Your weekly schedule and upcoming sessions." },
  { title: "Homework", feature: "F2", icon: "clipboard", text: "Assignments, due dates and your scores." },
  { title: "Payments", feature: "F11", icon: "wallet", text: "Pay tutors online and see your history." },
];

export default function StudentDashboardPage() {
  const { data, error, reload } = useDashboard(dashboardService.getStudentDashboard);

  const actions = (
    <>
      <Link to="/posts" className="tn-button is-ghost">
        <Icon name="search" size={16} /> Find tutors
      </Link>
      <Link to="/posts/new" className="tn-button is-primary">
        <Icon name="plus" size={16} /> New request
      </Link>
    </>
  );

  if (error && !data) {
    return (
      <DashboardLayout actions={actions}>
        <ErrorBox message={error} onRetry={reload} />
      </DashboardLayout>
    );
  }
  if (!data) {
    return (
      <DashboardLayout actions={actions}>
        <DashboardSkeleton />
      </DashboardLayout>
    );
  }

  const hasRequests = data.stats.my_requests > 0;

  return (
    <DashboardLayout actions={actions} subtitle={`Here's what's happening with your tuition search · member since ${formatDate(data.member_since)}`}>
      <div className="tn-stats">
        <StatCard icon="file" label="My requests" value={data.stats.my_requests} hint="Tuition requests you posted" />
        <StatCard icon="sparkle" label="Matching offers" value={data.stats.matching_offers} hint="Tutors for your subjects" tone="green" />
        <StatCard icon="bookmark" label="Saved offers" value={data.stats.saved_offers} hint="Shortlisted tutors" tone="blue" />
        <StatCard icon="users" label="Linked parents" value={data.stats.linked_parents} hint="Can follow your progress" tone="amber" />
      </div>

      <div className="tn-grid">
        <div className="tn-span-8 tn-stack">
          <Panel
            title="Best matches for you"
            subtitle={
              hasRequests
                ? "Teacher offers ranked by subject, level, days, time and your budget"
                : "Newest teacher offers. Post a request to get personal match scores."
            }
            action={
              <Link to="/posts" className="tn-link">
                Browse all
              </Link>
            }
          >
            {data.matches.length === 0 ? (
              <EmptyState
                icon="search"
                title="No matching offers yet"
                text="When tutors post offers for your subjects, they will appear here."
              />
            ) : (
              <div className="tn-match-list">
                {data.matches.map((match) => (
                  <MatchCard key={match.post.id} match={match} onChange={reload} />
                ))}
              </div>
            )}
          </Panel>

          <div className="tn-grid">
            <Panel
              className="tn-span-6"
              title="Fee insights"
              subtitle="What tutors charge for your subjects (whole course)"
            >
              {data.fee_insights.length === 0 ? (
                <EmptyState icon="chart" title="No data yet" text="Insights appear once tutors post offers for your subjects." />
              ) : (
                data.fee_insights.map((insight) => (
                  <PriceRange key={insight.subject} insight={insight} othersLabel="offers" mineLabel="Your budget" />
                ))
              )}
            </Panel>

            <Panel
              className="tn-span-6"
              title="My recent requests"
              action={
                <Link to="/my-posts" className="tn-link">
                  Manage
                </Link>
              }
            >
              {data.my_recent_requests.length === 0 ? (
                <EmptyState
                  icon="file"
                  title="No requests yet"
                  text="Tell tutors what you need."
                  action={
                    <Link to="/posts/new" className="tn-button is-primary">
                      Post a request
                    </Link>
                  }
                />
              ) : (
                <div className="tn-list">
                  {data.my_recent_requests.map((post) => (
                    <PostRow key={post.id} post={post} />
                  ))}
                </div>
              )}
            </Panel>
          </div>
        </div>

        <div className="tn-span-4 tn-stack">
          <Panel title="Getting started">
            <Checklist items={data.checklist} links={CHECKLIST_LINKS} />
          </Panel>

          <Panel title="Saved offers" subtitle="Your shortlist of tutors">
            {data.saved_posts.length === 0 ? (
              <EmptyState icon="bookmark" title="Nothing saved" text='Tap "Save" on an offer to shortlist it.' />
            ) : (
              <div className="tn-list">
                {data.saved_posts.map((post) => (
                  <PostRow key={post.id} post={post} end={<SavedRemove postId={post.id} onDone={reload} />} />
                ))}
              </div>
            )}
          </Panel>

          <ParentsPanel parents={data.parents} onChange={reload} />

          <Panel title="Recent activity">
            <ActivityFeed items={data.activity} />
          </Panel>
        </div>

        <Panel className="tn-span-12" title="Coming soon to your dashboard" subtitle="Planned TutorNest features that will appear here in the next sprints">
          <ComingSoon items={COMING_SOON} />
        </Panel>
      </div>
    </DashboardLayout>
  );
}

function SavedRemove({ postId, onDone }) {
  const [busy, setBusy] = useState(false);
  async function remove() {
    setBusy(true);
    try {
      await dashboardService.unsavePost(postId);
      await onDone();
    } finally {
      setBusy(false);
    }
  }
  return (
    <button type="button" className="tn-link" onClick={remove} disabled={busy} style={{ color: "var(--tn-muted)" }}>
      Remove
    </button>
  );
}

// The student shares their dashboard with up to two parents (by email)
function ParentsPanel({ parents, onChange }) {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleLink(event) {
    event.preventDefault();
    setMessage("");
    setError("");
    if (!email.trim()) {
      setError("Enter your parent's email first.");
      return;
    }
    setBusy(true);
    try {
      const result = await dashboardService.linkParent(email.trim());
      setMessage(result.message);
      setEmail("");
      await onChange();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleUnlink(parentId) {
    setMessage("");
    setError("");
    try {
      await dashboardService.unlinkParent(parentId);
      await onChange();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <Panel id="parents" title="My parents" subtitle="Linked parents can follow your tuition search (max 2)">
      {message && <div className="tn-alert is-success">{message}</div>}
      {error && <div className="tn-alert is-error">{error}</div>}

      {parents.length < 2 && (
        <form className="tn-inline-form" onSubmit={handleLink}>
          <input
            type="email"
            className="tn-input"
            placeholder="Parent's email"
            value={email}
            onChange={(event) => {
              setEmail(event.target.value);
              setError("");
            }}
          />
          <button type="submit" className="tn-button is-primary" disabled={busy}>
            <Icon name="link" size={15} /> Link
          </button>
        </form>
      )}

      {parents.length === 0 ? (
        <p className="tn-row-sub" style={{ margin: 0 }}>
          Your parent needs a TutorNest parent account first.
        </p>
      ) : (
        <div className="tn-list">
          {parents.map((parent) => (
            <div key={parent.id} className="tn-row">
              <div className="tn-avatar is-small">{initials(parent.full_name)}</div>
              <div className="tn-row-main">
                <div className="tn-row-title">{parent.full_name}</div>
                <div className="tn-row-sub">{parent.email}</div>
              </div>
              <button type="button" className="tn-link" style={{ color: "var(--tn-bad)" }} onClick={() => handleUnlink(parent.id)}>
                Remove
              </button>
            </div>
          ))}
        </div>
      )}
    </Panel>
  );
}
