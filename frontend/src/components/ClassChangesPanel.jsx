import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import * as calendarService from "../services/calendarService";
import * as sessionService from "../services/sessionService";
import { Panel } from "./dashboard/Widgets";
import ReliabilityBadge from "./ReliabilityBadge";

// On the calendar page: my reliability score, new schedules the student has to accept (F18), and
// requests to move a class (F16).
// reloadCount changes when the calendar is loaded again; onChange loads the calendar again.
export default function ClassChangesPanel({ role, reloadCount, onChange }) {
  const [data, setData] = useState(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let ignore = false;
    sessionService
      .getOverview()
      .then((result) => {
        if (!ignore) setData(result);
      })
      .catch((err) => {
        if (!ignore) setError(err.message);
      });
    return () => {
      ignore = true;
    };
  }, [reloadCount]);

  async function run(action) {
    setError("");
    setMessage("");
    setBusy(true);
    try {
      const result = await action();
      setMessage(result.message);
      onChange();
    } catch (err) {
      setError(err.message);
    }
    setBusy(false);
  }

  if (!data) {
    return error ? <div className="tn-alert is-error">{error}</div> : null;
  }

  return (
    <Panel
      title="Class changes"
      subtitle={`Cancel or move a class at least ${data.notice_hours} hours before it starts. Later cancellations lower your reliability score.`}
      action={<ReliabilityBadge reliability={data.reliability} />}
    >
      {message && <div className="tn-alert is-success">{message}</div>}
      {error && <div className="tn-alert is-error">{error}</div>}
      {data.requests.length + data.schedule_requests.length === 0 ? (
        <p className="tn-row-sub" style={{ margin: 0 }}>
          No requests are waiting.
        </p>
      ) : (
        <div className="tn-list">
          {data.schedule_requests.map((item) => (
            <ScheduleRequestRow key={item.series_id} item={item} role={role} busy={busy} onRun={run} noticeHours={data.notice_hours} />
          ))}
          {data.requests.map((lesson) => (
            <RequestRow key={lesson.id} lesson={lesson} role={role} busy={busy} onRun={run} />
          ))}
        </div>
      )}
    </Panel>
  );
}

// A new weekly schedule. The student accepts or declines it; the teacher waits or takes it back.
function ScheduleRequestRow({ item, role, busy, onRun, noticeHours }) {
  const [declining, setDeclining] = useState(false); // true while the student writes the reason
  const [reason, setReason] = useState("");
  const count = `${item.class_count} class${item.class_count === 1 ? "" : "es"}`;

  let title = `${item.teacher_name} wants to teach you ${item.subject}`;
  if (role === "teacher") {
    title = item.status === "declined" ? `${item.student_name} declined your classes` : `Waiting for ${item.student_name} to accept`;
  }

  function handleDecline(event) {
    event.preventDefault();
    onRun(() => calendarService.answerSchedule(item.series_id, false, reason.trim() || null));
  }

  return (
    <div className="tn-row" style={{ flexWrap: "wrap" }}>
      <div className="tn-row-main">
        <div className="tn-row-title">{title}</div>
        <div className="tn-row-sub">
          {item.subject}: {count}, {item.class_count > 1 ? `every ${item.weekday}` : item.weekday}, {item.local_start} - {item.local_end},{" "}
          from {item.first_date}
          {item.note && ` · ${item.note}`}
        </div>
        {item.decline_reason && <div className="tn-row-sub">Reason: {item.decline_reason}</div>}
        {role === "student" && item.starts_soon && (
          <div className="tn-row-sub" style={{ color: "var(--tn-warn)" }}>
            The first class is in less than {noticeHours} hours. If you accept and then cancel it, it counts as a late cancellation.
          </div>
        )}
      </div>

      {role === "teacher" && (
        <button
          type="button"
          className="tn-button is-ghost"
          disabled={busy}
          onClick={() => onRun(() => calendarService.deleteSchedule(item.series_id))}
        >
          {item.status === "declined" ? "Remove" : "Take back"}
        </button>
      )}

      {role === "student" && !declining && (
        <div className="tn-row-end" style={{ display: "flex", gap: 10, alignItems: "center" }}>
          <button
            type="button"
            className="tn-button is-primary"
            disabled={busy}
            onClick={() => onRun(() => calendarService.answerSchedule(item.series_id, true, null))}
          >
            Accept
          </button>
          <button type="button" className="tn-button is-ghost" disabled={busy} onClick={() => setDeclining(true)}>
            Decline
          </button>
          <Link className="tn-link" to={"/teachers/" + item.teacher_id}>
            Teacher profile
          </Link>
        </div>
      )}

      {declining && (
        <form onSubmit={handleDecline} style={{ display: "flex", gap: 10, flexWrap: "wrap", width: "100%" }}>
          <input
            className="tn-input"
            style={{ flex: 1, minWidth: 200 }}
            maxLength={300}
            placeholder={`Reason (optional, ${item.teacher_name} will see it)`}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
          <button type="submit" className="tn-button is-primary" disabled={busy}>
            Decline classes
          </button>
          <button type="button" className="tn-button is-ghost" onClick={() => setDeclining(false)}>
            Back
          </button>
        </form>
      )}
    </div>
  );
}

function RequestRow({ lesson, role, busy, onRun }) {
  const request = lesson.reschedule_request;
  const isMine = request.requested_by === role;
  const otherName = role === "teacher" ? lesson.student_name : lesson.teacher_name;

  return (
    <div className="tn-row" style={{ flexWrap: "wrap" }}>
      <div className="tn-row-main">
        <div className="tn-row-title">
          {isMine ? `Waiting for ${otherName} to answer` : `${otherName} asks for a new time`}
        </div>
        <div className="tn-row-sub">
          {lesson.subject}: {lesson.local_date}, {lesson.local_start} →{" "}
          <strong>
            {request.local_date}, {request.local_start} - {request.local_end}
          </strong>{" "}
          · {request.reason}
        </div>
        {request.holiday_name && (
          <div className="tn-row-sub" style={{ color: "var(--tn-bad)" }}>
            The new day is a public holiday: {request.holiday_name}
          </div>
        )}
      </div>
      <div className="tn-row-end" style={{ display: "flex", gap: 10, alignItems: "center" }}>
        {isMine ? (
          <button
            type="button"
            className="tn-button is-ghost"
            disabled={busy}
            onClick={() => onRun(() => sessionService.withdrawReschedule(lesson.id))}
          >
            Take back
          </button>
        ) : (
          <>
            <button
              type="button"
              className="tn-button is-primary"
              disabled={busy}
              onClick={() => onRun(() => sessionService.answerReschedule(lesson.id, true))}
            >
              Accept
            </button>
            <button
              type="button"
              className="tn-button is-ghost"
              disabled={busy}
              onClick={() => onRun(() => sessionService.answerReschedule(lesson.id, false))}
            >
              Decline
            </button>
          </>
        )}
        <Link className="tn-link" to={"/classes/" + lesson.id + "/change"}>
          Details
        </Link>
      </div>
    </div>
  );
}
