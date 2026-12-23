import { Link } from "react-router-dom";
import { HorizontalBars, WeeklyBarChart } from "../components/dashboard/Charts";
import DashboardLayout from "../components/dashboard/DashboardLayout";
import Icon from "../components/dashboard/Icon";
import { TicketStatusBadge } from "../components/support/SupportParts";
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
import { formatTaka, initials, timeAgo } from "../utils/format";

// Validated chart colours (colour-blind safe pair); the table view gives exact numbers
const REQUEST_COLOR = "#257de0";
const OFFER_COLOR = "#f47230";
const SIGNUP_COLOR = "#4f46e5";

const COMING_SOON = [
  { title: "Feedback quality", feature: "F14", icon: "star", text: "Average ratings and flagged reviews." },
  { title: "Payments", feature: "F11", icon: "wallet", text: "Transactions and platform commission." },
  { title: "Notifications", feature: "F19", icon: "bell", text: "Reminders for sessions and approvals." },
];

const ROLE_BADGE = {
  student: "is-primary",
  teacher: "is-approved",
  parent: "is-pending",
  admin: "is-neutral",
};

export default function AdminDashboardPage() {
  const { data, error, reload } = useDashboard(dashboardService.getAdminDashboard);

  const actions = (
    <Link to="/admin/course-verifications" className="tn-button is-primary">
      <Icon name="shield" size={16} /> Review verifications
    </Link>
  );

  if (error && !data) {
    return (
      <DashboardLayout title="Platform overview" actions={actions}>
        <ErrorBox message={error} onRetry={reload} />
      </DashboardLayout>
    );
  }
  if (!data) {
    return (
      <DashboardLayout title="Platform overview" actions={actions}>
        <DashboardSkeleton />
      </DashboardLayout>
    );
  }

  const { stats } = data;
  const newThisWeek = data.signups_by_week[data.signups_by_week.length - 1].count;
  const postsThisWeek = data.posts_by_week[data.posts_by_week.length - 1];
  const reviewed = stats.approved_verifications + stats.rejected_verifications;
  const approvalRate = reviewed ? Math.round((stats.approved_verifications / reviewed) * 100) : null;

  return (
    <DashboardLayout title="Platform overview" subtitle={`Welcome back, ${data.full_name} · live numbers from the database`} actions={actions}>
      <div className="tn-stats">
        <StatCard icon="users" label="Total users" value={stats.total_users} hint={`+${newThisWeek} in the last 7 days`} />
        <StatCard
          icon="file"
          label="Tuition posts"
          value={stats.requests + stats.offers}
          hint={`${stats.requests} requests · ${stats.offers} offers`}
          tone="blue"
        />
        <StatCard
          icon="clock"
          label="Pending verifications"
          value={stats.pending_verifications}
          hint={stats.pending_verifications ? "Teachers are waiting" : "All caught up"}
          tone="amber"
        />
        <StatCard
          icon="shield"
          label="Approval rate"
          value={approvalRate === null ? "—" : approvalRate + "%"}
          hint={`${stats.approved_verifications} approved · ${stats.rejected_verifications} rejected`}
          tone="green"
        />
      </div>

      <div className="tn-grid">
        <Panel className="tn-span-7" title="Tuition posts per week" subtitle={`Last 8 weeks · this week: ${postsThisWeek.requests} requests, ${postsThisWeek.offers} offers`}>
          <WeeklyBarChart
            ariaLabel="Student requests and teacher offers posted per week"
            rows={data.posts_by_week}
            series={[
              { key: "requests", label: "Student requests", color: REQUEST_COLOR },
              { key: "offers", label: "Teacher offers", color: OFFER_COLOR },
            ]}
          />
        </Panel>

        <Panel className="tn-span-5" title="New sign-ups per week" subtitle="Verified accounts, last 8 weeks">
          <WeeklyBarChart
            ariaLabel="New verified sign-ups per week"
            rows={data.signups_by_week}
            series={[{ key: "count", label: "Sign-ups", color: SIGNUP_COLOR }]}
          />
        </Panel>

        <Panel className="tn-span-4" title="Users by role">
          <HorizontalBars
            valueLabel="users"
            rows={[
              { label: "Students", value: stats.students },
              { label: "Teachers", value: stats.teachers },
              { label: "Parents", value: stats.parents },
              { label: "Admins", value: stats.admins },
            ]}
          />
          <div className="tn-row-sub" style={{ marginTop: 10 }}>
            {stats.parent_links} parent–student link{stats.parent_links === 1 ? "" : "s"}
          </div>
        </Panel>

        <Panel className="tn-span-4" title="Top subjects" subtitle="Most posted in the last 30 days">
          {data.top_subjects.length === 0 ? (
            <EmptyState icon="trend" title="No posts in the last 30 days" />
          ) : (
            <HorizontalBars
              valueLabel="posts"
              rows={data.top_subjects.map((row) => ({
                label: row.subject,
                value: row.count,
                hint: `avg ${formatTaka(row.avg_honorarium)}`,
              }))}
            />
          )}
        </Panel>

        <Panel
          className="tn-span-4"
          title="Verification queue"
          subtitle="Oldest first"
          action={
            <Link to="/admin/course-verifications" className="tn-link">
              Open queue
            </Link>
          }
        >
          {data.pending_queue.length === 0 ? (
            <EmptyState icon="check" title="All caught up" text="No course verifications are waiting." />
          ) : (
            <div className="tn-list">
              {data.pending_queue.map((request) => (
                <div key={request.id} className="tn-row">
                  <div className="tn-avatar is-small">{initials(request.teacher_name)}</div>
                  <div className="tn-row-main">
                    <div className="tn-row-title">{request.subject}</div>
                    <div className="tn-row-sub">
                      {request.teacher_name} · {request.files} file{request.files === 1 ? "" : "s"}
                    </div>
                  </div>
                  <div className="tn-row-end tn-row-sub">{timeAgo(request.created_at)}</div>
                </div>
              ))}
            </div>
          )}
        </Panel>

        <Panel
          className="tn-span-4"
          title="Support queue"
          subtitle={`${stats.open_tickets} open · ${stats.in_progress_tickets} in progress`}
          action={
            <Link to="/admin/support" className="tn-link">
              Open inbox
            </Link>
          }
        >
          {data.support_queue.length === 0 ? (
            <EmptyState icon="check" title="No open tickets" text="Nobody is waiting for support." />
          ) : (
            <div className="tn-list">
              {data.support_queue.map((ticket) => (
                <Link key={ticket.id} to={"/support/" + ticket.id} className="tn-ticket-row">
                  <div className="tn-avatar is-small">{initials(ticket.user_name)}</div>
                  <div className="tn-row-main">
                    <div className="tn-row-title">
                      {ticket.has_update && <span className="tn-dot" aria-label="New update" />}
                      {ticket.subject}
                    </div>
                    <div className="tn-row-sub">
                      {ticket.user_name} · {timeAgo(ticket.updated_at)}
                    </div>
                  </div>
                  <div className="tn-row-end">
                    <TicketStatusBadge status={ticket.status} />
                  </div>
                </Link>
              ))}
            </div>
          )}
        </Panel>

        <Panel className="tn-span-8" title="Newest members">
          {data.recent_users.length === 0 ? (
            <EmptyState icon="users" title="No users yet" />
          ) : (
            <table className="tn-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Email</th>
                  <th>Role</th>
                  <th className="is-number">Joined</th>
                </tr>
              </thead>
              <tbody>
                {data.recent_users.map((user) => (
                  <tr key={user.id}>
                    <td>
                      <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                        <div className="tn-avatar is-small">{initials(user.full_name)}</div>
                        <strong>{user.full_name}</strong>
                      </div>
                    </td>
                    <td style={{ color: "var(--tn-muted)" }}>{user.email}</td>
                    <td>
                      <span className={"tn-badge " + ROLE_BADGE[user.role]}>{user.role}</span>
                    </td>
                    <td className="is-number" style={{ color: "var(--tn-muted)" }}>
                      {timeAgo(user.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Panel>

        <Panel className="tn-span-12" title="Coming soon to the admin panel" subtitle="Planned TutorNest features">
          <ComingSoon items={COMING_SOON} />
        </Panel>
      </div>
    </DashboardLayout>
  );
}
