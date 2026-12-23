import { useState } from "react";
import { Link } from "react-router-dom";
import * as supportService from "../../services/supportService";
import { styles } from "../../styles/theme";
import { initials, timeAgo } from "../../utils/format";
import { categoryOf, statusOf } from "../../utils/supportOptions";
import Icon from "../dashboard/Icon";

export function TicketStatusBadge({ status }) {
  const look = statusOf(status);
  return <span className={"tn-badge " + look.badge}>{look.label}</span>;
}

export function CategoryTag({ category }) {
  const look = categoryOf(category);
  return (
    <span className="tn-ticket-category">
      <Icon name={look.icon} size={13} />
      {look.label}
    </span>
  );
}

export function TicketRow({ ticket, showUser }) {
  return (
    <Link to={"/support/" + ticket.id} className={"tn-ticket-row" + (ticket.has_update ? " has-update" : "")}>
      {showUser ? (
        <div className="tn-avatar is-small">{initials(ticket.user_name)}</div>
      ) : (
        <div className="tn-ticket-icon">
          <Icon name={categoryOf(ticket.category).icon} size={16} />
        </div>
      )}
      <div className="tn-row-main">
        <div className="tn-row-title">
          {ticket.has_update && <span className="tn-dot" aria-label="New update" />}
          {ticket.subject}
        </div>
        <div className="tn-row-sub">
          {showUser && (
            <>
              {ticket.user_name} <span className="tn-ticket-role">{ticket.user_role}</span> ·{" "}
            </>
          )}
          {categoryOf(ticket.category).label} · {ticket.reply_count} {ticket.reply_count === 1 ? "reply" : "replies"}
        </div>
      </div>
      <div className="tn-row-end">
        <TicketStatusBadge status={ticket.status} />
        <div className="tn-row-sub">{timeAgo(ticket.updated_at)}</div>
      </div>
    </Link>
  );
}

export function TicketFiles({ ticketId, files }) {
  const [error, setError] = useState("");

  if (!files || files.length === 0) return null;

  async function handleOpen(file) {
    setError("");
    try {
      await supportService.openTicketFile(ticketId, file.stored_name);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div style={{ marginTop: 10 }}>
      <span className="tn-row-sub">Attachments: </span>
      {files.map((file) => (
        <button key={file.stored_name} type="button" style={styles.fileLink} onClick={() => handleOpen(file)}>
          {file.original_name}
        </button>
      ))}
      {error && <div className="tn-alert is-error">{error}</div>}
    </div>
  );
}
