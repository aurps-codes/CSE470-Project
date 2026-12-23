import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import DashboardLayout from "../components/dashboard/DashboardLayout";
import Icon from "../components/dashboard/Icon";
import { DashboardSkeleton, Panel } from "../components/dashboard/Widgets";
import { CategoryTag, TicketFiles, TicketStatusBadge } from "../components/support/SupportParts";
import { useAuth } from "../context/AuthContext";
import * as supportService from "../services/supportService";
import { formatDate, initials, timeAgo } from "../utils/format";
import { STATUSES } from "../utils/supportOptions";

export default function TicketDetailPage() {
  const { ticketId } = useParams();
  const { user } = useAuth();
  const isAdmin = user.role === "admin";
  const backLink = isAdmin ? "/admin/support" : "/support";

  const [ticket, setTicket] = useState(null);
  const [loadError, setLoadError] = useState("");

  useEffect(() => {
    let ignore = false;
    supportService
      .getTicket(ticketId)
      .then((data) => {
        if (!ignore) setTicket(data);
      })
      .catch((err) => {
        if (!ignore) setLoadError(err.message);
      });
    return () => {
      ignore = true;
    };
  }, [ticketId]);

  const actions = (
    <Link to={backLink} className="tn-button is-ghost">
      <Icon name="list" size={16} /> {isAdmin ? "All tickets" : "My tickets"}
    </Link>
  );

  if (loadError) {
    return (
      <DashboardLayout title="Support ticket" actions={actions}>
        <div className="tn-panel">
          <div className="tn-alert is-error">{loadError}</div>
          <Link to={backLink} className="tn-link">
            Back to tickets
          </Link>
        </div>
      </DashboardLayout>
    );
  }

  if (!ticket) {
    return (
      <DashboardLayout title="Support ticket" actions={actions}>
        <DashboardSkeleton />
      </DashboardLayout>
    );
  }

  return (
    <DashboardLayout
      title={ticket.subject}
      subtitle={`Ticket opened ${formatDate(ticket.created_at)}`}
      actions={actions}
      refreshKey={ticket.id}
    >
      <div className="tn-grid">
        <Panel className="tn-span-8" title="Conversation">
          <ol className="tn-thread">
            <Message
              name={ticket.user_name}
              role={ticket.user_role}
              time={ticket.created_at}
              mine={!isAdmin}
              text={ticket.description}
            >
              <TicketFiles ticketId={ticket.id} files={ticket.files} />
            </Message>

            {ticket.entries.map((entry) =>
              entry.kind === "status" ? (
                <StatusEvent key={entry.id} entry={entry} />
              ) : (
                <Message
                  key={entry.id}
                  name={entry.author_name}
                  role={entry.author_role}
                  time={entry.created_at}
                  mine={(entry.author_role === "admin") === isAdmin}
                  text={entry.message}
                  status={entry.status}
                />
              )
            )}
          </ol>

          <ReplyForm ticket={ticket} isAdmin={isAdmin} onSaved={setTicket} />
        </Panel>

        <div className="tn-span-4 tn-stack">
          <DetailsPanel ticket={ticket} isAdmin={isAdmin} />
          <StatusPanel ticket={ticket} isAdmin={isAdmin} onSaved={setTicket} />
        </div>
      </div>
    </DashboardLayout>
  );
}

function Message({ name, role, time, mine, text, status, children }) {
  return (
    <li className={"tn-message" + (mine ? " is-mine" : "") + (role === "admin" ? " is-admin" : "")}>
      <div className="tn-avatar is-small">{role === "admin" ? <Icon name="shield" size={14} /> : initials(name)}</div>
      <div className="tn-message-body">
        <div className="tn-message-head">
          <strong>{role === "admin" ? "TutorNest support" : name}</strong>
          <span className="tn-ticket-role">{role}</span>
          <span className="tn-row-sub" title={new Date(time).toLocaleString()}>
            {timeAgo(time)}
          </span>
        </div>
        <div className="tn-message-text">{text}</div>
        {status && (
          <div className="tn-message-status">
            Status changed to <TicketStatusBadge status={status} />
          </div>
        )}
        {children}
      </div>
    </li>
  );
}

function StatusEvent({ entry }) {
  const who = entry.author_role === "admin" ? "Support" : entry.author_name;
  return (
    <li className="tn-thread-event">
      <Icon name="clock" size={13} />
      {who} marked this ticket <TicketStatusBadge status={entry.status} />
      <span>{timeAgo(entry.created_at)}</span>
    </li>
  );
}

function ReplyForm({ ticket, isAdmin, onSaved }) {
  const [message, setMessage] = useState("");
  const [nextStatus, setNextStatus] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    if (message.trim() === "") {
      setError("Please write a message.");
      return;
    }
    setError("");
    setBusy(true);
    try {
      const updated = await supportService.replyToTicket(ticket.id, message.trim(), nextStatus || null);
      onSaved(updated);
      setMessage("");
      setNextStatus("");
    } catch (err) {
      setError(err.message);
    }
    setBusy(false);
  }

  let hint = "";
  if (isAdmin && ticket.status === "open") hint = "Replying moves the ticket to In progress unless you choose another status.";
  if (!isAdmin && ticket.status === "resolved") hint = "This ticket is resolved. Replying will open it again.";

  return (
    <form onSubmit={handleSubmit} className="tn-reply">
      {error && <div className="tn-alert is-error">{error}</div>}
      <textarea
        className="tn-input"
        style={{ width: "100%" }}
        rows={4}
        maxLength={2000}
        placeholder={isAdmin ? "Write a reply to the user" : "Add more details or answer the admin"}
        value={message}
        onChange={(event) => setMessage(event.target.value)}
      />
      {hint && <div className="tn-row-sub">{hint}</div>}
      <div className="tn-reply-actions">
        {isAdmin && (
          <select
            className="tn-input tn-select"
            value={nextStatus}
            onChange={(event) => setNextStatus(event.target.value)}
            aria-label="Status after reply"
          >
            <option value="">Status: automatic</option>
            {STATUSES.map((status) => (
              <option key={status.value} value={status.value}>
                Set to {status.label}
              </option>
            ))}
          </select>
        )}
        <button type="submit" className="tn-button is-primary" disabled={busy}>
          {busy ? "Sending..." : "Send reply"}
        </button>
      </div>
    </form>
  );
}

function DetailsPanel({ ticket, isAdmin }) {
  return (
    <Panel title="Details">
      <dl className="tn-details">
        <dt>Status</dt>
        <dd>
          <TicketStatusBadge status={ticket.status} />
        </dd>
        <dt>Category</dt>
        <dd>
          <CategoryTag category={ticket.category} />
        </dd>
        {isAdmin && (
          <>
            <dt>Reported by</dt>
            <dd>
              {ticket.user_name} <span className="tn-ticket-role">{ticket.user_role}</span>
              <div className="tn-row-sub">{ticket.user_email}</div>
            </dd>
          </>
        )}
        <dt>Opened</dt>
        <dd>{formatDate(ticket.created_at)}</dd>
        <dt>Last activity</dt>
        <dd>{timeAgo(ticket.updated_at)}</dd>
        {ticket.resolved_at && (
          <>
            <dt>Resolved</dt>
            <dd>{formatDate(ticket.resolved_at)}</dd>
          </>
        )}
        <dt>Replies</dt>
        <dd>{ticket.reply_count}</dd>
      </dl>
    </Panel>
  );
}

function StatusPanel({ ticket, isAdmin, onSaved }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");

  async function change(status) {
    setError("");
    setBusy(status);
    try {
      onSaved(await supportService.updateStatus(ticket.id, status));
    } catch (err) {
      setError(err.message);
    }
    setBusy("");
  }

  if (!isAdmin) {
    if (ticket.status === "resolved") {
      return (
        <Panel title="Problem solved?">
          <p className="tn-row-sub" style={{ marginTop: 0 }}>
            This ticket is resolved. If the problem comes back, send a reply and it will open again.
          </p>
        </Panel>
      );
    }
    return (
      <Panel title="Problem solved?">
        <p className="tn-row-sub" style={{ marginTop: 0 }}>
          If your problem is fixed, let the admin know by closing the ticket.
        </p>
        {error && <div className="tn-alert is-error">{error}</div>}
        <button type="button" className="tn-button is-ghost" disabled={busy !== ""} onClick={() => change("resolved")}>
          <Icon name="check" size={16} />
          {busy ? "Saving..." : "Mark as resolved"}
        </button>
      </Panel>
    );
  }

  return (
    <Panel title="Update status" subtitle="The user is notified by email">
      {error && <div className="tn-alert is-error">{error}</div>}
      <div className="tn-status-options">
        {STATUSES.map((status) => {
          const current = ticket.status === status.value;
          return (
            <button
              key={status.value}
              type="button"
              className={"tn-status-option" + (current ? " is-active" : "")}
              disabled={current || busy !== ""}
              onClick={() => change(status.value)}
            >
              <span className={"tn-status-dot " + status.badge} />
              {busy === status.value ? "Saving..." : status.label}
              {current && <span className="tn-row-sub">current</span>}
            </button>
          );
        })}
      </div>
    </Panel>
  );
}
