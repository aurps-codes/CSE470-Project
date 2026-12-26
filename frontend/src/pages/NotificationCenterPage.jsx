import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import DashboardLayout from "../components/dashboard/DashboardLayout";
import { EmptyState, ErrorBox, Panel } from "../components/dashboard/Widgets";
import * as notificationService from "../services/notificationService";
import { timeAgo } from "../utils/format";

const KINDS = [
  { value: "all", label: "All" },
  { value: "session", label: "Classes" },
  { value: "payment", label: "Payments" },
  { value: "approval", label: "Approvals" },
];

// All reminders of the logged-in user (R19)
export default function NotificationCenterPage() {
  const [data, setData] = useState(null);
  const [kind, setKind] = useState("all");
  const [error, setError] = useState("");

  const load = useCallback(() => {
    notificationService
      .getNotifications()
      .then((result) => {
        setData(result);
        setError("");
      })
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    load();
    const timer = setInterval(load, 30000); // new reminders appear by themselves
    return () => clearInterval(timer);
  }, [load]);

  async function read(action) {
    try {
      await action();
      load();
    } catch (err) {
      setError(err.message);
    }
  }

  const items = data?.items.filter((item) => kind === "all" || item.kind === kind) ?? [];

  return (
    <DashboardLayout
      title="Notifications"
      subtitle="Reminders for classes, payments and approvals"
      refreshKey={data?.unread}
      actions={
        <button
          type="button"
          className="tn-button is-ghost"
          disabled={!data || data.unread === 0}
          onClick={() => read(notificationService.markAllRead)}
        >
          Mark all as read
        </button>
      }
    >
      {error && <ErrorBox message={error} onRetry={load} />}

      {data && (
        <Panel title="Your reminders" subtitle={`${data.unread} unread`}>
          <div style={{ display: "flex", gap: 8, marginBottom: 14, flexWrap: "wrap" }}>
            {KINDS.map((option) => (
              <button
                key={option.value}
                type="button"
                className={"tn-button " + (kind === option.value ? "is-primary" : "is-ghost")}
                onClick={() => setKind(option.value)}
              >
                {option.label}
              </button>
            ))}
          </div>

          {items.length === 0 ? (
            <EmptyState icon="bell" title="Nothing here yet" text="Your reminders will appear here." />
          ) : (
            <div className="tn-list">
              {items.map((item) => (
                <div key={item.id} className="tn-row">
                  <div className="tn-row-main">
                    <div className="tn-row-title" style={{ fontWeight: item.is_read ? 400 : 700 }}>
                      {item.title}
                    </div>
                    <div className="tn-row-sub">
                      {item.message} · {timeAgo(item.created_at)}
                    </div>
                  </div>
                  <div className="tn-row-end" style={{ display: "flex", gap: 12, alignItems: "center" }}>
                    {!item.is_read && <span className="tn-badge is-pending">New</span>}
                    {item.link !== "/notifications" && (
                      <Link to={item.link} className="tn-link" onClick={() => notificationService.markRead(item.id)}>
                        Open
                      </Link>
                    )}
                    {!item.is_read && (
                      <button type="button" className="tn-button is-ghost" onClick={() => read(() => notificationService.markRead(item.id))}>
                        Mark as read
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Panel>
      )}
    </DashboardLayout>
  );
}
