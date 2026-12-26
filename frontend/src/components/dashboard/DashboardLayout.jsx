import { useEffect, useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import * as notificationService from "../../services/notificationService";
import * as supportService from "../../services/supportService";
import "../../styles/dashboard.css";
import { firstName, greeting, initials, todayText } from "../../utils/format";
import Icon from "./Icon";

// Sidebar links for each role. "soon" links belong to features that are planned
// in the SRS but not built yet, so they are shown greyed out.
const NAV = {
  student: [
    { to: "/dashboard", label: "Dashboard", icon: "home" },
    { to: "/notifications", label: "Notifications", icon: "bell", notices: true },
    { to: "/posts", label: "Find tutors", icon: "search" },
    { to: "/posts/new", label: "New request", icon: "plus" },
    { to: "/my-posts", label: "My requests", icon: "list" },
    { to: "/schedule", label: "My classes", icon: "calendar" },
    { to: "/attendance", label: "Attendance", icon: "check" },
    { to: "/homework", label: "Homework", icon: "clipboard" },
    { label: "Payments", icon: "wallet", soon: true },
    { to: "/referrals", label: "Refer & earn", icon: "link" },
    { to: "/support", label: "Help & support", icon: "message", support: true },
  ],
  teacher: [
    { to: "/dashboard", label: "Dashboard", icon: "home" },
    { to: "/notifications", label: "Notifications", icon: "bell", notices: true },
    { to: "/posts", label: "Find students", icon: "search" },
    { to: "/posts/new", label: "New offer", icon: "plus" },
    { to: "/my-posts", label: "My offers", icon: "list" },
    { to: "/verify-course", label: "Verify a course", icon: "shield" },
    { to: "/homework", label: "Homework", icon: "clipboard" },
    { to: "/schedule", label: "Schedule", icon: "calendar" },
    { to: "/attendance", label: "Attendance", icon: "check" },
    { to: "/teachers/me", label: "My reviews", icon: "star" },
    { label: "Earnings", icon: "wallet", soon: true },
    { to: "/referrals", label: "Refer & earn", icon: "link" },
    { to: "/support", label: "Help & support", icon: "message", support: true },
  ],
  parent: [
    { to: "/dashboard", label: "Dashboard", icon: "home" },
    { to: "/notifications", label: "Notifications", icon: "bell", notices: true },
    { to: "/posts", label: "Browse tutors", icon: "search" },
    { to: "/homework", label: "Homework", icon: "clipboard" },
    { label: "Progress reports", icon: "file", soon: true },
    { to: "/schedule", label: "Classes", icon: "calendar" },
    { to: "/attendance", label: "Attendance", icon: "check" },
    { to: "/support", label: "Help & support", icon: "message", support: true },
  ],
  admin: [
    { to: "/dashboard", label: "Overview", icon: "chart" },
    { to: "/admin/course-verifications", label: "Verifications", icon: "shield" },
    { to: "/posts", label: "All posts", icon: "list" },
    { to: "/admin/support", label: "Support tickets", icon: "message", support: true },
    { label: "Feedback", icon: "star", soon: true },
  ],
};
// Page frame for every dashboard: sidebar on the left, greeting bar on top.
// `actions` are the buttons shown on the right of the greeting.
export default function DashboardLayout({ title, subtitle, actions, children, refreshKey }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [unreadTickets, setUnreadTickets] = useState(0);
  const [unreadNotices, setUnreadNotices] = useState(0);

  useEffect(() => {
    let ignore = false;
    notificationService
      .getUnreadCount()
      .then((data) => {
        if (!ignore) setUnreadNotices(data.count);
      })
      .catch(() => {});
    return () => {
      ignore = true;
    };
  }, [refreshKey]);

  useEffect(() => {
    let ignore = false;
    supportService
      .getUnreadCount()
      .then((data) => {
        if (!ignore) setUnreadTickets(data.count);
      })
      .catch(() => {});
    return () => {
      ignore = true;
    };
  }, [refreshKey]);

  async function handleLogout() {
    await logout();
    navigate("/login");
  }

  return (
    <div className="tn-shell">
      <aside className="tn-sidebar">
        <Link to="/dashboard" className="tn-brand">
          <span className="tn-brand-mark">
            <Icon name="cap" size={18} />
          </span>
          TutorNest
        </Link>

        <div className="tn-nav-label">Menu</div>
        <nav className="tn-nav">
          {NAV[user.role].map((item) =>
            item.soon ? (
              <span key={item.label} className="tn-nav-link is-disabled" title="Coming in a later sprint">
                <Icon name={item.icon} />
                {item.label}
                <span className="tn-nav-soon">Soon</span>
              </span>
            ) : (
              <NavLink
                key={item.to}
                to={item.to}
                end={!item.support}
                className={({ isActive }) => "tn-nav-link" + (isActive ? " is-active" : "")}
              >
                <Icon name={item.icon} />
                {item.label}
                {item.notices && unreadNotices > 0 && (
                  <span className="tn-nav-count" title={`${unreadNotices} unread notification(s)`}>
                    {unreadNotices}
                  </span>
                )}
                {item.support && unreadTickets > 0 && (
                  <span className="tn-nav-count" title={`${unreadTickets} ticket(s) with new activity`}>
                    {unreadTickets}
                  </span>
                )}
              </NavLink>
            )
          )}
        </nav>

        <div className="tn-user-card">
          <div className="tn-avatar">{initials(user.full_name)}</div>
          <div style={{ minWidth: 0 }}>
            <div className="tn-user-name">{user.full_name}</div>
            <div className="tn-user-role">{user.role}</div>
          </div>
          <button type="button" className="tn-icon-button" onClick={handleLogout} title="Log out" aria-label="Log out">
            <Icon name="logout" />
          </button>
        </div>
      </aside>

      <main className="tn-main">
        <div className="tn-topbar">
          <div>
            <h1 className="tn-greeting">
              {title || `${greeting()}, ${firstName(user.full_name)}`}
            </h1>
            <p className="tn-subtle">{subtitle || todayText()}</p>
          </div>
          {actions && <div className="tn-topbar-actions">{actions}</div>}
        </div>
        {children}
      </main>
    </div>
  );
}
