import { useState } from "react";
import { Link } from "react-router-dom";
import DashboardLayout from "../components/dashboard/DashboardLayout";
import MatchCard, { PostRow } from "../components/dashboard/MatchCard";
import {
  ComingSoon,
  DashboardSkeleton,
  EmptyState,
  ErrorBox,
  Panel,
  StatCard,
} from "../components/dashboard/Widgets";
import useDashboard from "../hooks/useDashboard";
import * as dashboardService from "../services/dashboardService";
import { formatDate, initials, timeAgo } from "../utils/format";

const COMING_SOON = [
  { title: "Progress reports", feature: "F17", icon: "file", text: "Automatic report twice a month by email." },
  { title: "Attendance", feature: "F20", icon: "calendar", text: "See which classes your child attended." },
  { title: "Homework scores", feature: "F2", icon: "clipboard", text: "Follow homework and marks." },
  { title: "Payments", feature: "F11", icon: "wallet", text: "Tuition payments made for your child." },
];

export default function ParentDashboardPage() {
  const { data, error, reload } = useDashboard(dashboardService.getParentDashboard);
  const [selectedId, setSelectedId] = useState(null);

  if (error && !data) {
    return (
      <DashboardLayout>
        <ErrorBox message={error} onRetry={reload} />
      </DashboardLayout>
    );
  }
  if (!data) {
    return (
      <DashboardLayout>
        <DashboardSkeleton />
      </DashboardLayout>
    );
  }

  // The first child is shown until the parent picks another tab
  const child = data.children.find((c) => c.id === selectedId) || data.children[0];

  return (
    <DashboardLayout subtitle={`Follow your children's tuition search · member since ${formatDate(data.member_since)}`}>
      <div className="tn-stats">
        <StatCard icon="users" label="Linked children" value={data.stats.children} hint="Students sharing with you" />
        <StatCard icon="file" label="Tuition requests" value={data.stats.total_requests} hint="Posted by your children" tone="blue" />
        <StatCard icon="sparkle" label="Matching offers" value={data.stats.matching_offers} hint="Tutors for their subjects" tone="green" />
      </div>

      {data.children.length === 0 ? (
        <Panel>
          <EmptyState
            icon="link"
            title="No children linked yet"
            text='Ask your child to log in as a student and add your email under "My parents" on their dashboard.'
          />
        </Panel>
      ) : (
        <>
          {data.children.length > 1 && (
            <div className="tn-tabs" role="tablist">
              {data.children.map((c) => (
                <button
                  key={c.id}
                  type="button"
                  role="tab"
                  aria-selected={c.id === child.id}
                  className={"tn-tab" + (c.id === child.id ? " is-active" : "")}
                  onClick={() => setSelectedId(c.id)}
                >
                  {c.full_name}
                </button>
              ))}
            </div>
          )}

          <div className="tn-grid">
            <div className="tn-span-4 tn-stack">
              <Panel>
                <div style={{ display: "flex", gap: 14, alignItems: "center", marginBottom: 16 }}>
                  <div className="tn-avatar" style={{ width: 52, height: 52, fontSize: 18 }}>
                    {initials(child.full_name)}
                  </div>
                  <div>
                    <div style={{ fontWeight: 700, fontSize: 17 }}>{child.full_name}</div>
                    <div className="tn-row-sub">{child.email}</div>
                  </div>
                </div>
                <div className="tn-list">
                  <InfoRow label="Linked since" value={formatDate(child.linked_at)} />
                  <InfoRow label="Requests posted" value={child.total_requests} />
                  <InfoRow label="Matching offers" value={child.matching_offers} />
                  <InfoRow label="Last request" value={child.last_request_at ? timeAgo(child.last_request_at) : "—"} />
                </div>
                {child.subjects.length > 0 && (
                  <>
                    <div className="tn-nav-label" style={{ padding: "14px 0 8px" }}>
                      Subjects
                    </div>
                    <div className="tn-chips">
                      {child.subjects.map((subject) => (
                        <span key={subject} className="tn-chip">
                          {subject}
                        </span>
                      ))}
                    </div>
                  </>
                )}
              </Panel>
            </div>

            <div className="tn-span-8 tn-stack">
              <Panel
                title={`Top tutors for ${child.full_name.split(" ")[0]}`}
                subtitle="Teacher offers that best fit your child's requests"
                action={
                  <Link to="/posts" className="tn-link">
                    Browse tutors
                  </Link>
                }
              >
                {child.top_matches.length === 0 ? (
                  <EmptyState icon="search" title="No matching tutors yet" />
                ) : (
                  <div className="tn-match-list">
                    {child.top_matches.map((match) => (
                      <MatchCard key={match.post.id} match={match} canSave={false} />
                    ))}
                  </div>
                )}
              </Panel>

              <Panel title="Recent tuition requests">
                {child.recent_requests.length === 0 ? (
                  <EmptyState icon="file" title="No requests yet" />
                ) : (
                  <div className="tn-list">
                    {child.recent_requests.map((post) => (
                      <PostRow key={post.id} post={post} />
                    ))}
                  </div>
                )}
              </Panel>
            </div>
          </div>
        </>
      )}

      <Panel className="tn-parent-soon" title="Coming soon to your dashboard" subtitle="Planned TutorNest features for parents">
        <ComingSoon items={COMING_SOON} />
      </Panel>
    </DashboardLayout>
  );
}

function InfoRow({ label, value }) {
  return (
    <div className="tn-row" style={{ padding: "8px 0" }}>
      <span className="tn-row-main" style={{ color: "var(--tn-muted)" }}>
        {label}
      </span>
      <strong>{value}</strong>
    </div>
  );
}
