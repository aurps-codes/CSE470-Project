import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import DashboardLayout from "../components/dashboard/DashboardLayout";
import Icon from "../components/dashboard/Icon";
import { EmptyState, ErrorBox, Panel } from "../components/dashboard/Widgets";
import StarRating from "../components/StarRating";
import { useAuth } from "../context/AuthContext";
import * as calendarService from "../services/calendarService";
import * as courseVerificationService from "../services/courseVerificationService";
import * as reviewService from "../services/reviewService";

// Class calendar (R18 / F18) for three roles:
//   teacher: schedules weekly classes (checked for double booking and public holidays)
//   student: sees their classes, and rates the teachers they have had classes with (F10)
//   parent:  sees the classes of their linked children
// Every date and time on this page is Bangladesh time (UTC+6).

const WIDE = { width: "100%", boxSizing: "border-box" };
const DAY_NAMES = ["Sat", "Sun", "Mon", "Tue", "Wed", "Thu", "Fri"]; // weeks start on Saturday
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

// ----- Date helpers. Dates are "YYYY-MM-DD" text, worked out in UTC so the browser's time zone never matters -----

function bangladeshToday() {
  return new Date(Date.now() + 6 * 60 * 60 * 1000).toISOString().slice(0, 10);
}

function addDays(isoDate, days) {
  const date = new Date(isoDate + "T00:00:00Z");
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

// Position in a Saturday-first week: Sat = 0 ... Fri = 6
function columnOf(isoDate) {
  return (new Date(isoDate + "T00:00:00Z").getUTCDay() + 1) % 7;
}

// The days shown for one month: whole weeks from the Saturday before the 1st
function monthGrid(year, month) {
  const first = `${year}-${String(month + 1).padStart(2, "0")}-01`;
  const daysInMonth = new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
  const start = addDays(first, -columnOf(first));
  const weeks = Math.ceil((columnOf(first) + daysInMonth) / 7);
  return { start, end: addDays(start, weeks * 7 - 1), days: weeks * 7 };
}

function prettyDate(isoDate) {
  return new Date(isoDate + "T00:00:00Z").toLocaleDateString("en-GB", {
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
}

export default function CalendarPage() {
  const { user } = useAuth();
  const today = bangladeshToday();
  const [shownMonth, setShownMonth] = useState({ year: Number(today.slice(0, 4)), month: Number(today.slice(5, 7)) - 1 });
  const [calendar, setCalendar] = useState(null);
  const [error, setError] = useState("");
  const [fileError, setFileError] = useState("");
  const [reloadCount, setReloadCount] = useState(0); // add 1 to load the calendar again

  const grid = monthGrid(shownMonth.year, shownMonth.month);

  useEffect(() => {
    let ignore = false; // stops a slow, old answer from overwriting a newer one
    calendarService
      .getCalendar(grid.start, grid.end)
      .then((data) => {
        if (!ignore) {
          setCalendar(data);
          setError("");
        }
      })
      .catch((err) => {
        if (!ignore) setError(err.message);
      });
    return () => {
      ignore = true;
    };
  }, [grid.start, grid.end, reloadCount]);

  function reload() {
    setReloadCount((count) => count + 1);
  }

  function moveMonth(step) {
    const index = shownMonth.year * 12 + shownMonth.month + step;
    setShownMonth({ year: Math.floor(index / 12), month: index % 12 });
  }

  function showMonthOf(isoDate) {
    setShownMonth({ year: Number(isoDate.slice(0, 4)), month: Number(isoDate.slice(5, 7)) - 1 });
    reload();
  }

  async function handleDownload() {
    setFileError("");
    try {
      await calendarService.downloadCalendarFile();
    } catch (err) {
      setFileError(err.message);
    }
  }

  const subtitles = {
    teacher: "Plan weekly classes without double booking. Public holidays come from NagerAPI.",
    student: "Your weekly classes, and the teachers you can rate",
    parent: "Classes of your linked children",
  };

  const actions = (
    <button type="button" className="tn-button is-ghost" onClick={handleDownload} title="Import this file in Google Calendar, Outlook or your phone">
      <Icon name="calendar" size={16} /> Download calendar file
    </button>
  );

  return (
    <DashboardLayout title={user.role === "teacher" ? "Schedule" : "My classes"} subtitle={subtitles[user.role]} actions={actions}>
      {fileError && <div className="tn-alert is-error">{fileError}</div>}
      {user.role === "teacher" && <ScheduleForm onSaved={showMonthOf} />}

      {error && !calendar ? (
        <ErrorBox message={error} onRetry={reload} />
      ) : (
        <MonthView
          calendar={calendar}
          grid={grid}
          shownMonth={shownMonth}
          today={today}
          role={user.role}
          onMove={moveMonth}
          onToday={() => showMonthOf(today)}
          onChange={reload}
        />
      )}

      {user.role === "student" && <MyTeachers />}
    </DashboardLayout>
  );
}

// ----- Teacher: plan a weekly schedule -----

const EMPTY_FORM = {
  student_email: "",
  subject: "",
  first_date: "",
  start_time: "17:00",
  duration_minutes: "60",
  weeks: "4",
  skip_holidays: true,
  note: "",
};

function Field({ label, children, hint }) {
  return (
    <div style={{ marginBottom: 12, flex: 1, minWidth: 150 }}>
      <label style={{ display: "block", fontWeight: 600, marginBottom: 4 }}>{label}</label>
      {children}
      {hint && <div className="tn-row-sub">{hint}</div>}
    </div>
  );
}

function ScheduleForm({ onSaved }) {
  const [subjects, setSubjects] = useState(null); // the teacher's verified subjects (F4)
  const [form, setForm] = useState(EMPTY_FORM);
  const [preview, setPreview] = useState(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    courseVerificationService
      .getVerifiedSubjects()
      .then((data) => {
        setSubjects(data.subjects);
        if (data.subjects.length > 0) {
          setForm((old) => ({ ...old, subject: old.subject || data.subjects[0] }));
        }
      })
      .catch((err) => setError(err.message));
  }, []);

  function setField(name) {
    return (event) => {
      const value = event.target.type === "checkbox" ? event.target.checked : event.target.value;
      setForm({ ...form, [name]: value });
      setPreview(null); // the old check no longer matches the form
      setMessage("");
    };
  }

  function requestBody() {
    return {
      student_email: form.student_email,
      subject: form.subject,
      first_date: form.first_date,
      start_time: form.start_time,
      duration_minutes: Number(form.duration_minutes),
      weeks: Number(form.weeks),
      skip_holidays: form.skip_holidays,
      note: form.note.trim() || null,
    };
  }

  async function handleCheck(event) {
    event.preventDefault();
    setError("");
    setMessage("");
    setBusy(true);
    try {
      setPreview(await calendarService.checkSchedule(requestBody()));
    } catch (err) {
      setPreview(null);
      setError(err.message);
    }
    setBusy(false);
  }

  async function handleSave() {
    setError("");
    setBusy(true);
    try {
      const result = await calendarService.createSchedule(requestBody());
      setMessage(result.message);
      setPreview(null);
      setForm({ ...EMPTY_FORM, subject: form.subject });
      onSaved(result.classes[0].local_date); // show the month of the first class
    } catch (err) {
      setError(err.message);
    }
    setBusy(false);
  }

  if (subjects !== null && subjects.length === 0) {
    return (
      <Panel title="Schedule a class">
        <EmptyState
          icon="shield"
          title="Verify a course first"
          text="You can schedule classes only for subjects the admin has verified for you."
          action={
            <Link to="/verify-course" className="tn-button is-primary">
              Verify a course
            </Link>
          }
        />
      </Panel>
    );
  }

  return (
    <Panel title="Schedule a class" subtitle="Same day and time every week. Check for clashes, then save.">
      {message && <div className="tn-alert is-success">{message}</div>}
      {error && <div className="tn-alert is-error">{error}</div>}

      <form onSubmit={handleCheck}>
        <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
          <Field label="Student's email">
            <input type="email" className="tn-input" style={WIDE} value={form.student_email} onChange={setField("student_email")} required />
          </Field>
          <Field label="Subject" hint="Only your verified subjects">
            <select className="tn-input" style={WIDE} value={form.subject} onChange={setField("subject")} required>
              {(subjects || []).map((subject) => (
                <option key={subject} value={subject}>
                  {subject}
                </option>
              ))}
            </select>
          </Field>
        </div>

        <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
          <Field label="First class">
            <input type="date" className="tn-input" style={WIDE} min={bangladeshToday()} value={form.first_date} onChange={setField("first_date")} required />
          </Field>
          <Field label="Start time" hint="Bangladesh time">
            <input type="time" className="tn-input" style={WIDE} value={form.start_time} onChange={setField("start_time")} required />
          </Field>
          <Field label="Length">
            <select className="tn-input" style={WIDE} value={form.duration_minutes} onChange={setField("duration_minutes")}>
              <option value="30">30 minutes</option>
              <option value="45">45 minutes</option>
              <option value="60">1 hour</option>
              <option value="90">1.5 hours</option>
              <option value="120">2 hours</option>
            </select>
          </Field>
          <Field label="Repeat for" hint="1 = a single class">
            <input type="number" className="tn-input" style={WIDE} min="1" max="26" value={form.weeks} onChange={setField("weeks")} required />
          </Field>
        </div>

        <Field label="Note (optional)">
          <input className="tn-input" style={WIDE} maxLength={300} placeholder="e.g. Bring the chapter 3 sheet" value={form.note} onChange={setField("note")} />
        </Field>

        <label style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 14, cursor: "pointer" }}>
          <input type="checkbox" checked={form.skip_holidays} onChange={setField("skip_holidays")} />
          Leave out weeks that fall on a public holiday
        </label>

        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <button type="submit" className="tn-button is-ghost" disabled={busy || subjects === null}>
            {busy && !preview ? "Checking..." : "Check for clashes"}
          </button>
          <button
            type="button"
            className="tn-button is-primary"
            disabled={busy || !preview || !preview.can_save}
            onClick={handleSave}
            title={preview ? "" : "Check for clashes first"}
          >
            {busy && preview
              ? "Saving..."
              : preview && preview.can_save
                ? `Save ${preview.ok_count} class${preview.ok_count === 1 ? "" : "es"}`
                : "Save schedule"}
          </button>
        </div>
      </form>

      {preview && <PreviewTable preview={preview} />}
    </Panel>
  );
}

const STATUS_BADGES = {
  ok: { text: "OK", className: "is-approved" },
  holiday: { text: "Holiday, left out", className: "is-pending" },
  conflict: { text: "Clash", className: "is-rejected" },
};

// Badges are capitalised by the dashboard styles; these are sentences, so keep them as written
const SENTENCE = { textTransform: "none" };

function PreviewTable({ preview }) {
  return (
    <div style={{ marginTop: 18 }}>
      <div className="tn-chips" style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 10 }}>
        <span className="tn-badge is-approved" style={SENTENCE}>
          {preview.ok_count} can be saved
        </span>
        <span className="tn-badge is-pending" style={SENTENCE}>
          {preview.holiday_count} public holiday{preview.holiday_count === 1 ? "" : "s"} left out
        </span>
        <span className="tn-badge is-rejected" style={SENTENCE}>
          {preview.conflict_count} clash{preview.conflict_count === 1 ? "" : "es"}
        </span>
      </div>
      {preview.holiday_source === "unavailable" && (
        <div className="tn-alert is-error">Public holidays could not be loaded from NagerAPI right now, so holidays were not checked.</div>
      )}
      {preview.conflict_count > 0 && (
        <div className="tn-alert is-error">Some weeks clash with another class. Change the day or time and check again.</div>
      )}

      <div style={{ overflowX: "auto" }}>
        <table className="tn-table">
          <thead>
            <tr>
              <th>Week</th>
              <th>Date</th>
              <th>Time</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {preview.classes.map((item) => (
              <tr key={item.week}>
                <td>{item.week}</td>
                <td>{prettyDate(item.local_date)}</td>
                <td>
                  {item.local_start} - {item.local_end}
                </td>
                <td>
                  <span className={"tn-badge " + STATUS_BADGES[item.status].className} style={SENTENCE}>
                    {STATUS_BADGES[item.status].text}
                  </span>
                  {item.holiday_name && <div className="tn-row-sub">{item.holiday_name}</div>}
                  {item.conflict && <div className="tn-row-sub" style={{ color: "var(--tn-bad)" }}>{item.conflict}</div>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// ----- Month calendar with classes and public holidays -----

function MonthView({ calendar, grid, shownMonth, today, role, onMove, onToday, onChange }) {
  const loaded = calendar !== null && calendar.start === grid.start;
  const classes = loaded ? calendar.classes : [];
  const holidays = loaded ? calendar.holidays : [];
  const monthKey = `${shownMonth.year}-${String(shownMonth.month + 1).padStart(2, "0")}`;
  const classesThisMonth = classes.filter((item) => item.local_date.startsWith(monthKey));

  const days = [];
  for (let i = 0; i < grid.days; i++) {
    days.push(addDays(grid.start, i));
  }

   const holidaySource =
    loaded && calendar.holiday_source === "unavailable"
      ? `Public holidays (${calendar.holiday_country}) could not be loaded from NagerAPI right now.`
      : "";

  const navigation = (
    <div style={{ display: "flex", gap: 6 }}>
      <button type="button" className="tn-button is-ghost" onClick={() => onMove(-1)} aria-label="Previous month">
        ‹
      </button>
      <button type="button" className="tn-button is-ghost" onClick={onToday}>
        Today
      </button>
      <button type="button" className="tn-button is-ghost" onClick={() => onMove(1)} aria-label="Next month">
        ›
      </button>
    </div>
  );

  return (
    <Panel title={`${MONTHS[shownMonth.month]} ${shownMonth.year}`} subtitle={loaded ? holidaySource : "Loading..."} action={navigation}>
      <div style={{ overflowX: "auto" }}>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(7, minmax(92px, 1fr))", gap: 4, minWidth: 660 }}>
          {DAY_NAMES.map((name) => (
            <div key={name} className="tn-row-sub" style={{ fontWeight: 600, textAlign: "center", padding: "4px 0" }}>
              {name}
            </div>
          ))}
          {days.map((day) => (
            <DayCell
              key={day}
              day={day}
              inMonth={day.startsWith(monthKey)}
              isToday={day === today}
              holidays={holidays.filter((holiday) => holiday.date === day)}
              classes={classes.filter((item) => item.local_date === day)}
              role={role}
            />
          ))}
        </div>
      </div>

      <h3 style={{ fontSize: 15, margin: "22px 0 4px" }}>Classes in {MONTHS[shownMonth.month]}</h3>
      {!loaded ? (
        <p className="tn-row-sub">Loading...</p>
      ) : classesThisMonth.length === 0 ? (
        <EmptyState
          icon="calendar"
          title="No classes this month"
          text={
            role === "teacher"
              ? "Use the form above to schedule a class."
              : role === "student"
                ? "When a teacher schedules a class with you, it will appear here."
                : "Classes of your linked children will appear here."
          }
        />
      ) : (
        <div className="tn-list">
          {classesThisMonth.map((item) => (
            <ClassRow key={item.id} item={item} role={role} onChange={onChange} />
          ))}
        </div>
      )}
    </Panel>
  );
}

function DayCell({ day, inMonth, isToday, holidays, classes, role }) {
  const isHoliday = holidays.length > 0;
  return (
    <div
      style={{
        minHeight: 86,
        borderRadius: 10,
        padding: 6,
        border: isToday ? "2px solid var(--tn-primary)" : "1px solid var(--tn-border)",
        background: isHoliday ? "var(--tn-bad-soft)" : inMonth ? "var(--tn-surface)" : "var(--tn-bg)",
        opacity: inMonth ? 1 : 0.55,
      }}
    >
      <div style={{ fontSize: 12, fontWeight: 700, color: isHoliday ? "var(--tn-bad)" : "var(--tn-text)" }}>{Number(day.slice(8))}</div>
      {holidays.map((holiday) => (
        <div key={holiday.name} title={holiday.local_name} style={{ fontSize: 11, color: "var(--tn-bad)", lineHeight: 1.25 }}>
          {holiday.name}
        </div>
      ))}
      {classes.map((item) => (
        <div
          key={item.id}
          title={`${item.subject} ${item.local_start}-${item.local_end}`}
          style={{
            marginTop: 3,
            fontSize: 11,
            lineHeight: 1.3,
            padding: "2px 5px",
            borderRadius: 6,
            background: "var(--tn-primary-soft)",
            color: "var(--tn-primary-dark)",
            overflow: "hidden",
            whiteSpace: "nowrap",
            textOverflow: "ellipsis",
          }}
        >
          <strong>{item.local_start}</strong> {item.subject}
          <div style={{ color: "var(--tn-muted)" }}>{role === "teacher" ? item.student_name : item.teacher_name}</div>
        </div>
      ))}
    </div>
  );
}

function ClassRow({ item, role, onChange }) {
  const [error, setError] = useState("");
  const otherPerson = role === "teacher" ? item.student_name : item.teacher_name;

  async function handleRemoveSchedule() {
    if (!window.confirm(`Remove all ${item.series_size} classes of this schedule with ${item.student_name}?`)) return;
    setError("");
    try {
      await calendarService.deleteSchedule(item.series_id);
      onChange();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="tn-row" style={{ alignItems: "flex-start", flexWrap: "wrap" }}>
      <div className="tn-avatar is-small" style={{ background: "var(--tn-primary-soft)", color: "var(--tn-primary)" }}>
        <Icon name="clock" size={15} />
      </div>
      <div className="tn-row-main">
        <div className="tn-row-title">
          {item.subject} · {prettyDate(item.local_date)}, {item.local_start} - {item.local_end}
        </div>
        <div className="tn-row-sub">
          {role === "teacher" ? "With " : "Teacher: "}
          {otherPerson}
          {role === "parent" && ` · Child: ${item.student_name}`}
          {` · Class ${item.class_number} of ${item.series_size}`}
          {item.note && ` · ${item.note}`}
        </div>
        {error && <div className="tn-alert is-error" style={{ marginTop: 6 }}>{error}</div>}
      </div>
      <div className="tn-row-end" style={{ display: "flex", gap: 12, alignItems: "center" }}>
        <Link className="tn-link" to={"/classes/" + item.id}>
          Open class
        </Link>
        <a className="tn-link" href={calendarService.googleCalendarLink(item, otherPerson)} target="_blank" rel="noreferrer">
          Add to Google Calendar
        </a>
        {role !== "teacher" && (
          <Link className="tn-link" to={"/teachers/" + item.teacher_id}>
            Teacher profile
          </Link>
        )}
        {role === "teacher" && (
          <button type="button" className="tn-link" style={{ color: "var(--tn-bad)" }} onClick={handleRemoveSchedule}>
            Remove schedule
          </button>
        )}
      </div>
    </div>
  );
}

// ----- Student: teachers I have had classes with, and my rating of each (F10) -----

function MyTeachers() {
  const [teachers, setTeachers] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    reviewService
      .getMyTeachers()
      .then(setTeachers)
      .catch((err) => setError(err.message));
  }, []);

  return (
    <Panel title="Rate your teachers" subtitle="After your first class with a teacher, you can give them 1 to 5 stars">
      {error && <div className="tn-alert is-error">{error}</div>}
      {teachers === null ? (
        !error && <p className="tn-row-sub">Loading...</p>
      ) : teachers.length === 0 ? (
        <EmptyState icon="star" title="No teachers to rate yet" text="Teachers appear here after your first class with them." />
      ) : (
        <div className="tn-list">
          {teachers.map((teacher) => (
            <div key={teacher.teacher_id} className="tn-row">
              <div className="tn-row-main">
                <div className="tn-row-title">{teacher.teacher_name}</div>
                <div className="tn-row-sub">
                  {teacher.subjects.join(", ")} · {teacher.classes_taken} class{teacher.classes_taken === 1 ? "" : "es"} so far ·{" "}
                  {teacher.average_rating === null ? "no ratings yet" : `${teacher.average_rating} average from ${teacher.review_count}`}
                </div>
              </div>
              <div className="tn-row-end" style={{ display: "flex", gap: 10, alignItems: "center" }}>
                {teacher.my_review ? (
                  <>
                    <span className="tn-row-sub" style={{ marginTop: 0 }}>
                      You gave
                    </span>
                    <StarRating value={teacher.my_review.rating} />
                  </>
                ) : (
                  <span className="tn-badge is-pending" style={{ textTransform: "none" }}>
                    Not rated
                  </span>
                )}
                <Link to={"/teachers/" + teacher.teacher_id} className="tn-button is-ghost">
                  {teacher.my_review ? "View" : "Rate"}
                </Link>
              </div>
            </div>
          ))}
        </div>
      )}
    </Panel>
  );
}