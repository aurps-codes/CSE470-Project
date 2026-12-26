import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import DashboardLayout from "../components/dashboard/DashboardLayout";
import { EmptyState, ErrorBox, Panel } from "../components/dashboard/Widgets";
import ReliabilityBadge from "../components/ReliabilityBadge";
import { useAuth } from "../context/AuthContext";
import * as sessionService from "../services/sessionService";
import { classDay, clockTime } from "../utils/classTime";

const WIDE = { width: "100%", marginBottom: 10 };
const LABEL = { display: "block", fontWeight: 600, marginBottom: 4 };

// Cancel one class, or ask for a new time (R16 / F16)
export default function SessionPage() {
  const { classId } = useParams();
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [reloadCount, setReloadCount] = useState(0); // add 1 to load the class again

  useEffect(() => {
    let ignore = false;
    sessionService
      .getOptions(classId)
      .then((result) => {
        if (!ignore) {
          setData(result);
          setError("");
        }
      })
      .catch((err) => {
        if (!ignore) setError(err.message);
      });
    return () => {
      ignore = true;
    };
  }, [classId, reloadCount]);

  function handleDone(text) {
    setMessage(text);
    setReloadCount((count) => count + 1);
  }

  const back = (
    <Link to="/schedule" className="tn-button is-ghost">
      Back to classes
    </Link>
  );

  if (!data) {
    return (
      <DashboardLayout title="Cancel or reschedule" actions={back}>
        {error ? <ErrorBox message={error} /> : <p className="tn-row-sub">Loading...</p>}
      </DashboardLayout>
    );
  }

  const lesson = data.lesson;
  const otherName = user.role === "teacher" ? lesson.student_name : lesson.teacher_name;

  return (
    <DashboardLayout
      title="Cancel or reschedule"
      subtitle={`${lesson.subject} with ${otherName} · ${classDay(lesson.start_at)}, ${lesson.local_start} - ${lesson.local_end}`}
      actions={back}
    >
      {message && <div className="tn-alert is-success">{message}</div>}
      {error && <div className="tn-alert is-error">{error}</div>}

      {lesson.status === "cancelled" ? (
        <Panel>
          <EmptyState
            icon="x"
            title="This class is cancelled"
            text={`Cancelled by the ${lesson.cancelled_by}. Reason: ${lesson.cancel_reason}`}
          />
        </Panel>
      ) : (
        <div className="tn-grid">
          <Panel className="tn-span-6" title="Move to another time" subtitle={`${otherName} has to accept the new time`}>
            <RescheduleSection data={data} role={user.role} otherName={otherName} onDone={handleDone} />
          </Panel>
          <Panel
            className="tn-span-6"
            title="Cancel this class"
            subtitle={`Free until ${classDay(data.deadline)}, ${clockTime(data.deadline)}`}
            action={<ReliabilityBadge reliability={data.reliability} />}
          >
            {data.can_cancel ? (
              <CancelForm data={data} otherName={otherName} onDone={handleDone} />
            ) : (
              <p className="tn-row-sub">{data.why_not_cancel}</p>
            )}
          </Panel>
        </div>
      )}
    </DashboardLayout>
  );
}

function RescheduleSection({ data, role, otherName, onDone }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const lesson = data.lesson;
  const request = lesson.reschedule_request;

  async function run(action) {
    setError("");
    setBusy(true);
    try {
      const result = await action();
      onDone(result.message);
    } catch (err) {
      setError(err.message);
    }
    setBusy(false);
  }

  if (request) {
    const isMine = request.requested_by === role;
    return (
      <>
        {error && <div className="tn-alert is-error">{error}</div>}
        <p style={{ marginTop: 0 }}>
          {isMine ? "You asked" : `${otherName} asks`} for <strong>{request.local_date}</strong>, {request.local_start} -{" "}
          {request.local_end}.
          <br />
          <span className="tn-row-sub">Reason: {request.reason}</span>
        </p>
        {request.holiday_name && <p className="tn-row-sub">This day is a public holiday: {request.holiday_name}</p>}
        <div style={{ display: "flex", gap: 10 }}>
          {isMine ? (
            <button type="button" className="tn-button is-ghost" disabled={busy} onClick={() => run(() => sessionService.withdrawReschedule(lesson.id))}>
              Take back the request
            </button>
          ) : (
            <>
              <button type="button" className="tn-button is-primary" disabled={busy} onClick={() => run(() => sessionService.answerReschedule(lesson.id, true))}>
                Accept
              </button>
              <button type="button" className="tn-button is-ghost" disabled={busy} onClick={() => run(() => sessionService.answerReschedule(lesson.id, false))}>
                Decline
              </button>
            </>
          )}
        </div>
      </>
    );
  }

  if (data.why_not_reschedule) {
    return <p className="tn-row-sub">{data.why_not_reschedule}</p>;
  }
  return <RescheduleForm lesson={lesson} busy={busy} error={error} onRun={run} />;
}

function RescheduleForm({ lesson, busy, error, onRun }) {
  const [newDate, setNewDate] = useState("");
  const [newTime, setNewTime] = useState(lesson.local_start);
  const [reason, setReason] = useState("");

  function handleSubmit(event) {
    event.preventDefault();
    onRun(() => sessionService.requestReschedule(lesson.id, newDate, newTime, reason));
  }

  return (
    <form onSubmit={handleSubmit}>
      {error && <div className="tn-alert is-error">{error}</div>}
      <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
        <div style={{ flex: 1, minWidth: 140 }}>
          <label style={LABEL} htmlFor="new-date">
            New date
          </label>
          <input id="new-date" type="date" className="tn-input" style={WIDE} value={newDate} onChange={(event) => setNewDate(event.target.value)} required />
        </div>
        <div style={{ flex: 1, minWidth: 140 }}>
          <label style={LABEL} htmlFor="new-time">
            Start time (Bangladesh)
          </label>
          <input id="new-time" type="time" className="tn-input" style={WIDE} value={newTime} onChange={(event) => setNewTime(event.target.value)} required />
        </div>
      </div>
      <label style={LABEL} htmlFor="move-reason">
        Reason
      </label>
      <input id="move-reason" className="tn-input" style={WIDE} minLength={5} maxLength={300} value={reason} onChange={(event) => setReason(event.target.value)} required />
      <button type="submit" className="tn-button is-primary" disabled={busy}>
        {busy ? "Sending..." : "Ask for this time"}
      </button>
    </form>
  );
}

function CancelForm({ data, otherName, onDone }) {
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    const warning = data.is_late ? ` You will lose ${data.penalty} reliability points.` : "";
    if (!window.confirm("Cancel this class?" + warning)) return;
    setError("");
    setBusy(true);
    try {
      const result = await sessionService.cancelClass(data.lesson.id, reason);
      onDone(result.message);
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      {error && <div className="tn-alert is-error">{error}</div>}
      {data.is_late && (
        <div className="tn-alert is-error">
          Less than {data.notice_hours} hours are left, so this is a late cancellation. It lowers your reliability score by{" "}
          {data.penalty} points.
        </div>
      )}
      <label style={LABEL} htmlFor="cancel-reason">
        Reason ({otherName} will see it)
      </label>
      <textarea id="cancel-reason" className="tn-input" style={WIDE} rows={3} minLength={5} maxLength={300} value={reason} onChange={(event) => setReason(event.target.value)} required />
      <button type="submit" className="tn-button is-ghost" style={{ color: "var(--tn-bad)" }} disabled={busy}>
        {busy ? "Cancelling..." : "Cancel class"}
      </button>
    </form>
  );
}
