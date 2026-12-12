import { Link } from "react-router-dom";
import { HorizontalBars, PriceRange } from "../components/dashboard/Charts";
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
  StatusBadge,
} from "../components/dashboard/Widgets";
import useDashboard from "../hooks/useDashboard";
import * as dashboardService from "../services/dashboardService";
import { formatDate, formatTaka, timeAgo } from "../utils/format";

const CHECKLIST_LINKS = {
  submit_verification: "/verify-course",
  get_verified: "/verify-course",
  post_offer: "/posts/new",
};

const COMING_SOON = [
  { title: "Trial requests", feature: "F8", icon: "sparkle", text: "Accept or decline demo class requests." },
  { title: "Schedule", feature: "F18", icon: "calendar", text: "Weekly calendar without double booking." },
  { title: "Homework", feature: "F2", icon: "clipboard", text: "Assign, collect and mark homework." },
  { title: "Earnings", feature: "F13", icon: "wallet", text: "Monthly income after platform commission." },
];

export default function TeacherDashboardPage() {
  const { data, error, reload } = useDashboard(dashboardService.getTeacherDashboard);

  const canPost = data ? data.verified_subjects.length > 0 : false;
  const actions = (
    <>
      <Link to="/verify-course" className="tn-button is-ghost">
        <Icon name="shield" size={16} /> Verify a course
      </Link>
      {canPost && (
        <Link to="/posts/new" className="tn-button is-primary">
          <Icon name="plus" size={16} /> New offer
        </Link>
      )}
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

  return (
    <DashboardLayout actions={actions} subtitle={`Your teaching overview · member since ${formatDate(data.member_since)}`}>
      <div className="tn-stats">
        <StatCard icon="shield" label="Verified subjects" value={data.stats.verified_subjects} hint="You can post offers for these" tone="green" />
        <StatCard icon="clock" label="Pending reviews" value={data.stats.pending_verifications} hint="Waiting for the admin" tone="amber" />
        <StatCard icon="file" label="My offers" value={data.stats.my_offers} hint="Teaching offers you posted" />
        <StatCard icon="users" label="Student requests" value={data.stats.matching_requests} hint="For your verified subjects" tone="blue" />
      </div>

      {data.verified_subjects.length === 0 && (
        <div className="tn-panel" style={{ marginBottom: 20, display: "flex", gap: 14, alignItems: "center", background: "#eef2ff", borderColor: "#c7d2fe" }}>
          <div className="tn-stat-icon" style={{ background: "#fff", color: "#4f46e5" }}>
            <Icon name="shield" size={20} />
          </div>
          <div style={{ flex: 1 }}>
            <strong>Get verified to start teaching</strong>
            <div className="tn-row-sub">
              Upload your certificates for a subject. Once the admin approves it, you can post offers and see matching students.
            </div>
          </div>
          <Link to="/verify-course" className="tn-button is-primary">
            Verify now
          </Link>
        </div>
      )}

      <div className="tn-grid">
        <div className="tn-span-8 tn-stack">
          <Panel
            title="Students looking for you"
            subtitle="Requests for your verified subjects, ranked against your offers"
            action={
              <Link to="/posts" className="tn-link">
                Browse all
              </Link>
            }
          >
            {data.matches.length === 0 ? (
              <EmptyState
                icon="users"
                title={data.verified_subjects.length ? "No matching requests right now" : "Verify a subject first"}
                text={
                  data.verified_subjects.length
                    ? "New student requests for your subjects will appear here."
                    : "Matching students appear once a subject is verified."
                }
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
            <Panel className="tn-span-6" title="Subject demand" subtitle="Most requested subjects in the last 30 days">
              {data.subject_demand.length === 0 ? (
                <EmptyState icon="trend" title="No requests yet" text="Demand appears as students post requests." />
              ) : (
                <HorizontalBars
                  valueLabel="requests"
                  rows={data.subject_demand.map((row) => ({
                    label: row.subject,
                    value: row.count,
                    hint: `avg ${formatTaka(row.avg_honorarium)}`,
                    highlight: row.is_mine ? "Verified" : "",
                  }))}
                />
              )}
            </Panel>

            <Panel className="tn-span-6" title="Student budgets" subtitle="What students offer for your subjects">
              {data.budget_insights.length === 0 ? (
                <EmptyState icon="chart" title="No data yet" text="Budgets appear once students request your subjects." />
              ) : (
                data.budget_insights.map((insight) => (
                  <PriceRange key={insight.subject} insight={insight} othersLabel="requests" mineLabel="Your fee" />
                ))
              )}
            </Panel>
          </div>

          <Panel
            title="My recent offers"
            action={
              <Link to="/my-posts" className="tn-link">
                Manage
              </Link>
            }
          >
            {data.my_recent_offers.length === 0 ? (
              <EmptyState icon="file" title="No offers yet" text="Post an offer for one of your verified subjects." />
            ) : (
              <div className="tn-list">
                {data.my_recent_offers.map((post) => (
                  <PostRow key={post.id} post={post} />
                ))}
              </div>
            )}
          </Panel>
        </div>

        <div className="tn-span-4 tn-stack">
          <Panel title="Getting started">
            <Checklist items={data.checklist} links={CHECKLIST_LINKS} />
          </Panel>

          <Panel
            title="Verification status"
            action={
              <Link to="/verify-course" className="tn-link">
                Details
              </Link>
            }
          >
            {data.verified_subjects.length > 0 && (
              <div className="tn-chips" style={{ marginBottom: 12 }}>
                {data.verified_subjects.map((subject) => (
                  <span key={subject} className="tn-chip is-good">
                    ✓ {subject}
                  </span>
                ))}
              </div>
            )}
            {data.verifications.length === 0 ? (
              <EmptyState icon="shield" title="No submissions yet" />
            ) : (
              <div className="tn-list">
                {data.verifications.slice(0, 5).map((request) => (
                  <div key={request.id} className="tn-row">
                    <div className="tn-row-main">
                      <div className="tn-row-title">{request.subject}</div>
                      <div className="tn-row-sub">
                        Submitted {timeAgo(request.created_at)}
                        {request.rejection_reason ? ` · ${request.rejection_reason}` : ""}
                      </div>
                    </div>
                    <StatusBadge status={request.status} />
                  </div>
                ))}
              </div>
            )}
          </Panel>

          <Panel title="Saved requests" subtitle="Students you want to contact">
            {data.saved_posts.length === 0 ? (
              <EmptyState icon="bookmark" title="Nothing saved" text='Tap "Save" on a request to keep it here.' />
            ) : (
              <div className="tn-list">
                {data.saved_posts.map((post) => (
                  <PostRow key={post.id} post={post} />
                ))}
              </div>
            )}
          </Panel>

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
