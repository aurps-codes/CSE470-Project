import { useCallback, useEffect, useState } from "react";
import DashboardLayout from "../components/dashboard/DashboardLayout";
import { EmptyState, ErrorBox, Panel, StatCard } from "../components/dashboard/Widgets";
import * as reportService from "../services/reportService";
import { formatDate } from "../utils/format";

const ATTENDANCE_BADGES = { Attended: "is-approved", Missed: "is-rejected", Upcoming: "is-neutral" };
const HOMEWORK_BADGES = {
  Marked: "is-approved",
  Submitted: "is-primary",
  Pending: "is-pending",
  "Not submitted": "is-rejected",
};

function periodText(report) {
  return formatDate(report.period_start) + " – " + formatDate(report.period_end);
}

function percentText(value) {
  return value === null ? "—" : value + "%";
}

// The dropdown choices: this half-month, the last one, then any older saved reports.
// Only the first two have a "name", because only they can be generated; older ones are just sent.
function periodOptions(periods, reports) {
  const options = [
    { name: "current", title: "This half-month", ...periods.current },
    { name: "previous", title: "Last half-month", ...periods.previous },
  ];
  reports.forEach((r) => {
    if (!options.some((o) => o.start === r.period_start)) {
      options.push({ start: r.period_start, end: r.period_end });
    }
  });
  return options;
}

// Half-month progress reports of the parent's linked children (F17)
export default function ReportPage() {
  const [data, setData] = useState(null); // { periods, children, reports }
  const [childId, setChildId] = useState(null);
  const [chosenStart, setChosenStart] = useState(null); // first day of the period picked in the dropdown
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState(null); // { type: "success" | "error", text }
  const [loadError, setLoadError] = useState("");

  const load = useCallback(() => {
    reportService
      .getReports()
      .then((result) => {
        setData(result);
        setLoadError("");
      })
      .catch((err) => setLoadError(err.message));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  // The first child and their newest report are shown until the parent picks others.
  const child = data && (data.children.find((c) => c.id === childId) || data.children[0]);
  const reports = child ? data.reports.filter((r) => r.student_id === child.id) : [];
  const periods = child ? periodOptions(data.periods, reports) : [];
  const start = chosenStart || reports[0]?.period_start || data?.periods.current.start;
  const report = reports.find((r) => r.period_start === start); // none yet for this period
  const selected = periods.find((p) => p.start === start);

  async function run(action) {
    setBusy(true);
    setNotice(null);
    try {
      await action();
    } catch (err) {
      setNotice({ type: "error", text: err.message });
    }
    setBusy(false);
  }

  function showResult(result) {
    setNotice({ type: result.email_status === "failed" ? "error" : "success", text: result.message });
  }

  // Current and last half-month are made again with the latest data; an older one is sent as saved
  function handleSend() {
    run(async () => {
      if (!selected.name) {
        showResult(await reportService.emailReport(report.id));
        return;
      }
      const result = await reportService.generateReport(child.id, selected.name);
      showResult(result);
      setChosenStart(result.report.period_start);
      setData(await reportService.getReports());
    });
  }

  function handleDownload() {
    run(() => reportService.downloadReport(report));
  }

  function selectChild(id) {
    setChildId(id);
    setChosenStart(null);
    setNotice(null);
    load(); // fetch the latest data
  }

  return (
    <DashboardLayout title="Progress reports" subtitle="Sent to your email after the 15th and the last day of each month">
      {loadError && <ErrorBox message={loadError} onRetry={load} />}

      {data && data.children.length === 0 && (
        <Panel>
          <EmptyState
            icon="link"
            title="No children linked yet"
            text='Ask your child to log in as a student and add your email under "My parents" on their dashboard.'
          />
        </Panel>
      )}

      {child && (
        <div className="tn-stack">
          {data.children.length > 1 && (
            <div className="tn-tabs" role="tablist">
              {data.children.map((c) => (
                <button
                  key={c.id}
                  type="button"
                  role="tab"
                  aria-selected={c.id === child.id}
                  className={"tn-tab" + (c.id === child.id ? " is-active" : "")}
                  onClick={() => selectChild(c.id)}
                >
                  {c.full_name}
                </button>
              ))}
            </div>
          )}

          <Panel title={"Reports for " + child.full_name} subtitle="This and last half-month show the latest data. You can also email a report to yourself.">
            {notice && <div className={"tn-alert is-" + notice.type}>{notice.text}</div>}
            <div style={{ display: "flex", flexWrap: "wrap", gap: 10, alignItems: "center" }}>
              <select
                className="tn-input"
                style={{ width: "auto", flex: "none" }}
                value={start}
                aria-label="Period"
                onChange={(event) => {
                  setChosenStart(event.target.value);
                  setNotice(null);
                  load(); // fetch the latest data
                }}
              >
                {periods.map((p) => (
                  <option key={p.start} value={p.start}>
                    {(p.title ? p.title + ": " : "") + formatDate(p.start) + " – " + formatDate(p.end)}
                  </option>
                ))}
              </select>
              <button
                type="button"
                className="tn-button is-primary"
                disabled={busy}
                onClick={handleSend}
              >
                {busy ? "Sending..." : "Send Email"}
              </button>
            </div>
          </Panel>

          {!report ? (
            <Panel>
              <EmptyState icon="file" title="No report for this period yet" text="Use the button above to create it." />
            </Panel>
          ) : (
            <ReportView report={report} busy={busy} onDownload={handleDownload} />
          )}
        </div>
      )}
    </DashboardLayout>
  );
}

function ReportView({ report, busy, onDownload }) {
  const summary = report.summary;

  return (
    <>
      <Panel
        title={periodText(report)}
        subtitle={"Generated on " + formatDate(report.generated_at)}
        action={
          <button type="button" className="tn-button is-ghost" disabled={busy} onClick={onDownload}>
            Download PDF
          </button>
        }
      >
        <div className="tn-row-sub">
          Subjects: {summary.subjects.join(", ") || "—"}
        </div>
      </Panel>

      <div className="tn-stats">
        <StatCard
          icon="check"
          label="Attendance"
          value={percentText(summary.attendance_percent)}
          hint={`${summary.classes_attended} attended · ${summary.classes_missed} missed`}
          tone="green"
        />
        <StatCard
          icon="calendar"
          label="Classes"
          value={summary.classes_total}
          hint={`${summary.hours_attended} hours attended · ${summary.classes_upcoming} upcoming`}
          tone="blue"
        />
        <StatCard
          icon="clipboard"
          label="Homework submitted"
          value={`${summary.homework_submitted} / ${summary.homework_total}`}
          hint={`${summary.homework_late} late · ${summary.homework_missing} not submitted`}
        />
        <StatCard
          icon="star"
          label="Average score"
          value={percentText(summary.average_score_percent)}
          hint={`${summary.homework_marked} marked`}
          tone="amber"
        />
      </div>

      <Panel title="Classes and attendance">
        {report.classes.length === 0 ? (
          <EmptyState icon="calendar" title="No classes in this period" />
        ) : (
          <div style={{ overflowX: "auto" }}>
            <table className="tn-table">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Time</th>
                  <th>Subject</th>
                  <th>Teacher</th>
                  <th>Attendance</th>
                </tr>
              </thead>
              <tbody>
                {report.classes.map((item, index) => (
                  <tr key={index}>
                    <td>{formatDate(item.date)}</td>
                    <td>
                      {item.start} - {item.end}
                    </td>
                    <td>
                      {item.subject}
                      {item.note && <div className="tn-row-sub">{item.note}</div>}
                    </td>
                    <td>{item.teacher_name}</td>
                    <td>
                      <span className={"tn-badge " + ATTENDANCE_BADGES[item.attendance]}>{item.attendance}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      <Panel title="Homework and scores">
        {report.homework.length === 0 ? (
          <EmptyState icon="clipboard" title="No homework in this period" />
        ) : (
          <div style={{ overflowX: "auto" }}>
            <table className="tn-table">
              <thead>
                <tr>
                  <th>Homework</th>
                  <th>Due</th>
                  <th>Status</th>
                  <th>Score</th>
                  <th>Feedback</th>
                </tr>
              </thead>
              <tbody>
                {report.homework.map((item, index) => (
                  <tr key={index}>
                    <td>
                      {item.title}
                      <div className="tn-row-sub">{item.teacher_name}</div>
                    </td>
                    <td>{formatDate(item.due_date)}</td>
                    <td>
                      <span className={"tn-badge " + HOMEWORK_BADGES[item.status]}>
                        {item.status}
                        {item.is_late && " (late)"}
                      </span>
                    </td>
                    <td>{item.score === null ? "—" : `${item.score} / ${item.max_score}`}</td>
                    <td>{item.feedback || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </>
  );
}
