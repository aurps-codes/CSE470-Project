import { useEffect, useState } from "react";
import DashboardLayout from "../components/dashboard/DashboardLayout";
import { EmptyState, ErrorBox, Panel } from "../components/dashboard/Widgets";
import { useAuth } from "../context/AuthContext";
import * as homeworkService from "../services/homeworkService";
import { styles } from "../styles/theme";
import { formatDate } from "../utils/format";

const WIDE = { width: "100%", boxSizing: "border-box" };

// Same limits as "Verify a Course" (the server checks them again)
const MAX_FILES = 5;
const MAX_FILE_MB = 5;
const ALLOWED = [".pdf", ".png", ".jpg", ".jpeg"];

// Returns an error text, or "" when the chosen files are fine
function checkFiles(files) {
  if (files.length > MAX_FILES) return `You can upload at most ${MAX_FILES} files.`;
  for (const file of files) {
    const name = file.name.toLowerCase();
    if (!ALLOWED.some((extension) => name.endsWith(extension))) {
      return "Only PDF, PNG and JPG files are allowed.";
    }
    if (file.size > MAX_FILE_MB * 1024 * 1024) return `Each file must be ${MAX_FILE_MB} MB or smaller.`;
  }
  return "";
}

// Multi-file chooser, the same input as in "Verify a Course".
// Changing the key (resetKey) clears the chosen files after a successful send.
function FileInput({ label, hint, resetKey, onChange }) {
  return (
    <div style={{ marginBottom: 12 }}>
      <label style={{ display: "block", fontWeight: 600, marginBottom: 4 }}>{label}</label>
      <input
        key={resetKey}
        type="file"
        multiple
        accept=".pdf,.png,.jpg,.jpeg"
        style={styles.fileInput}
        onChange={(event) => onChange(Array.from(event.target.files))}
      />
      <div className="tn-row-sub">{hint || "Optional. PDF, PNG, JPG, up to 5 files, 5 MB each."}</div>
    </div>
  );
}

// Names of the attached files. Clicking one opens it in a new tab (it needs the login token).
function AttachedFiles({ homeworkId, files, title }) {
  const [error, setError] = useState("");

  if (!files || files.length === 0) return null;

  async function handleOpen(file) {
    setError("");
    try {
      await homeworkService.openHomeworkFile(homeworkId, file.stored_name);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div style={{ margin: "8px 0" }}>
      <span className="tn-row-sub">{title} </span>
      {files.map((file) => (
        <button key={file.stored_name} type="button" style={styles.fileLink} onClick={() => handleOpen(file)}>
          {file.original_name}
        </button>
      ))}
      {error && <div className="tn-alert is-error">{error}</div>}
    </div>
  );
}

function Field({ label, children }) {
  return (
    <div style={{ marginBottom: 12 }}>
      <label style={{ display: "block", fontWeight: 600, marginBottom: 4 }}>{label}</label>
      {children}
    </div>
  );
}

// Homework page for three roles (R2 / F2):
//   teacher: assigns homework, marks submissions
//   student: reads homework, submits an answer, sees the score
//   parent:  read-only list of the linked children's homework and scores
export default function HomeworkPage() {
  const { user } = useAuth();
  const [homework, setHomework] = useState(null);
  const [error, setError] = useState("");

  function load() {
    return homeworkService
      .getHomework()
      .then((data) => {
        setHomework(data);
        setError("");
      })
      .catch((err) => setError(err.message));
  }

  useEffect(() => {
    let ignore = false; // stops a slow, old answer from overwriting a newer one
    homeworkService
      .getHomework()
      .then((data) => {
        if (!ignore) setHomework(data);
      })
      .catch((err) => {
        if (!ignore) setError(err.message);
      });
    return () => {
      ignore = true;
    };
  }, []);

  const subtitles = {
    teacher: "Assign homework to your students and mark their answers",
    student: "Your assignments, answers and scores",
    parent: "Homework and scores of your linked children",
  };

  return (
    <DashboardLayout title="Homework" subtitle={subtitles[user.role]}>
      {user.role === "teacher" && <AssignForm onAssigned={load} />}

      <Panel title={user.role === "teacher" ? "Assigned homework" : "All homework"}>
        {error && !homework ? (
          <ErrorBox message={error} onRetry={load} />
        ) : homework === null ? (
          <p className="tn-row-sub">Loading...</p>
        ) : homework.length === 0 ? (
          <EmptyState
            icon="clipboard"
            title="No homework yet"
            text={
              user.role === "teacher"
                ? "Use the form above to assign homework to a student."
                : user.role === "student"
                  ? "When a teacher assigns homework, it will appear here."
                  : "Homework of your linked children will appear here. A student links a parent from the student dashboard."
            }
          />
        ) : (
          homework.map((item) => (
            <HomeworkItem key={item.id} item={item} role={user.role} onChange={load} />
          ))
        )}
      </Panel>
    </DashboardLayout>
  );
}

// ----- Teacher: assign homework -----

const EMPTY_FORM = { student_email: "", title: "", description: "", due_date: "", max_score: "100" };

function AssignForm({ onAssigned }) {
  const [form, setForm] = useState(EMPTY_FORM);
  const [files, setFiles] = useState([]);
  const [fileInputKey, setFileInputKey] = useState(0); // changing the key clears the file input
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  // Today's date (yyyy-mm-dd) so the date picker does not allow the past
  const today = new Date().toISOString().slice(0, 10);

  function setField(name) {
    return (event) => setForm({ ...form, [name]: event.target.value });
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setMessage("");

    const fileError = checkFiles(files);
    if (fileError) {
      setError(fileError);
      return;
    }

    setBusy(true);
    try {
      await homeworkService.assignHomework(
        {
          student_email: form.student_email,
          title: form.title,
          description: form.description,
          due_date: form.due_date,
          max_score: Number(form.max_score),
        },
        files
      );
      setForm(EMPTY_FORM);
      setFiles([]);
      setFileInputKey(fileInputKey + 1);
      setMessage("Homework assigned.");
      await onAssigned();
    } catch (err) {
      setError(err.message);
    }
    setBusy(false);
  }

  return (
    <Panel title="Assign homework" subtitle="Give the student's email, a task and a due date">
      {message && <div className="tn-alert is-success">{message}</div>}
      {error && <div className="tn-alert is-error">{error}</div>}

      <form onSubmit={handleSubmit}>
        <Field label="Student's email">
          <input
            type="email"
            className="tn-input"
            style={WIDE}
            value={form.student_email}
            onChange={setField("student_email")}
            required
          />
        </Field>
        <Field label="Title">
          <input
            className="tn-input"
            style={WIDE}
            value={form.title}
            onChange={setField("title")}
            minLength={3}
            maxLength={100}
            placeholder="e.g. Chapter 3 problems"
            required
          />
        </Field>
        <Field label="Task">
          <textarea
            className="tn-input"
            style={WIDE}
            rows={4}
            value={form.description}
            onChange={setField("description")}
            minLength={3}
            maxLength={2000}
            required
          />
        </Field>
        <FileInput
          label="Attachments (question sheet, worksheet)"
          resetKey={fileInputKey}
          onChange={setFiles}
        />
        <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
          <div style={{ flex: 1, minWidth: 160 }}>
            <Field label="Due date">
              <input
                type="date"
                className="tn-input"
                style={WIDE}
                min={today}
                value={form.due_date}
                onChange={setField("due_date")}
                required
              />
            </Field>
          </div>
          <div style={{ flex: 1, minWidth: 160 }}>
            <Field label="Full marks">
              <input
                type="number"
                className="tn-input"
                style={WIDE}
                min="1"
                max="1000"
                value={form.max_score}
                onChange={setField("max_score")}
                required
              />
            </Field>
          </div>
        </div>
        <button type="submit" className="tn-button is-primary" disabled={busy}>
          {busy ? "Assigning..." : "Assign homework"}
        </button>
      </form>
    </Panel>
  );
}

// ----- One homework (all roles) -----

function statusOf(item) {
  if (!item.submission) return { text: "Not submitted", className: "is-pending" };
  if (item.submission.score === null) return { text: "Waiting for marks", className: "is-primary" };
  return { text: `Score ${item.submission.score}/${item.max_score}`, className: "is-approved" };
}

function HomeworkItem({ item, role, onChange }) {
  const [error, setError] = useState("");
  const status = statusOf(item);
  const submission = item.submission;

  async function handleDelete() {
    if (!window.confirm("Delete this homework and its answer?")) return;
    try {
      await homeworkService.deleteHomework(item.id);
      await onChange();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div style={{ borderTop: "1px solid var(--tn-border)", padding: "16px 0" }}>
      <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
        <div>
          <strong style={{ fontSize: 15 }}>{item.title}</strong>
          <div className="tn-row-sub">
            {role === "teacher" ? `For ${item.student_name}` : `By ${item.teacher_name}`}
            {role === "parent" && ` · Child: ${item.student_name}`}
            {" · Due "}
            {formatDate(item.due_date + "T00:00:00")}
            {` · Full marks ${item.max_score}`}
          </div>
        </div>
        <div>
          {submission && submission.is_late && (
            <span className="tn-badge is-rejected" style={{ marginRight: 6 }}>
              Late
            </span>
          )}
          <span className={"tn-badge " + status.className}>{status.text}</span>
        </div>
      </div>

      <p style={{ whiteSpace: "pre-wrap", margin: "10px 0" }}>{item.description}</p>
      <AttachedFiles homeworkId={item.id} files={item.files} title="Attached by teacher:" />
      {error && <div className="tn-alert is-error">{error}</div>}

      {submission && (
        <div style={{ background: "var(--tn-bg)", borderRadius: 10, padding: 12, marginBottom: 10 }}>
          <div className="tn-row-sub" style={{ marginTop: 0 }}>
            Answer submitted {formatDate(submission.submitted_at)}
          </div>
          {submission.answer && <div style={{ whiteSpace: "pre-wrap", marginTop: 4 }}>{submission.answer}</div>}
          <AttachedFiles homeworkId={item.id} files={submission.files} title="Attached files:" />
          {submission.score !== null && submission.feedback && (
            <div style={{ marginTop: 8 }}>
              <strong>Feedback:</strong> {submission.feedback}
            </div>
          )}
        </div>
      )}

      {role === "student" && (!submission || submission.score === null) && (
        <AnswerForm item={item} onChange={onChange} />
      )}
      {role === "teacher" && submission && submission.score === null && (
        <MarkForm item={item} onChange={onChange} />
      )}
      {role === "teacher" && (
        <button type="button" className="tn-link" style={{ color: "var(--tn-bad)", marginTop: 8 }} onClick={handleDelete}>
          Delete homework
        </button>
      )}
    </div>
  );
}

// ----- Student: submit (or change) an answer -----

function AnswerForm({ item, onChange }) {
  const submission = item.submission;
  const [answer, setAnswer] = useState(submission ? submission.answer : "");
  const [files, setFiles] = useState([]);
  const [fileInputKey, setFileInputKey] = useState(0); // changing the key clears the file input
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");

    const hasOldFiles = submission !== null && submission.files.length > 0;
    if (answer.trim() === "" && files.length === 0 && !hasOldFiles) {
      setError("Please write an answer or attach a file.");
      return;
    }
    const fileError = checkFiles(files);
    if (fileError) {
      setError(fileError);
      return;
    }

    setBusy(true);
    try {
      await homeworkService.submitAnswer(item.id, answer, files);
      setFiles([]);
      setFileInputKey(fileInputKey + 1);
      await onChange();
    } catch (err) {
      setError(err.message);
    }
    setBusy(false);
  }

  return (
    <form onSubmit={handleSubmit}>
      {error && <div className="tn-alert is-error">{error}</div>}
      <textarea
        className="tn-input"
        style={{ ...WIDE, marginBottom: 8 }}
        rows={4}
        maxLength={5000}
        placeholder="Write your answer here"
        value={answer}
        onChange={(event) => setAnswer(event.target.value)}
      />
      <FileInput
        label="Attach files"
        resetKey={fileInputKey}
        onChange={setFiles}
        hint={
          submission && submission.files.length > 0
            ? "Optional. Choosing new files replaces the files you attached before."
            : "Optional. PDF, PNG, JPG, up to 5 files, 5 MB each. You can send text, files or both."
        }
      />
      <button type="submit" className="tn-button is-primary" disabled={busy}>
        {busy ? "Submitting..." : submission ? "Update answer" : "Submit answer"}
      </button>
    </form>
  );
}

// ----- Teacher: mark a submission -----

function MarkForm({ item, onChange }) {
  const [score, setScore] = useState("");
  const [feedback, setFeedback] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      await homeworkService.markHomework(item.id, Number(score), feedback.trim() || null);
      await onChange();
    } catch (err) {
      setError(err.message);
    }
    setBusy(false);
  }

  return (
    <form onSubmit={handleSubmit}>
      {error && <div className="tn-alert is-error">{error}</div>}
      <div className="tn-inline-form" style={{ flexWrap: "wrap" }}>
        <input
          type="number"
          className="tn-input"
          style={{ flex: "0 0 120px" }}
          min="0"
          max={item.max_score}
          step="any"
          placeholder={`Score / ${item.max_score}`}
          value={score}
          onChange={(event) => setScore(event.target.value)}
          required
        />
        <input
          className="tn-input"
          style={{ flex: "1 1 200px" }}
          maxLength={1000}
          placeholder="Feedback (optional)"
          value={feedback}
          onChange={(event) => setFeedback(event.target.value)}
        />
        <button type="submit" className="tn-button is-primary" disabled={busy}>
          {busy ? "Saving..." : "Save marks"}
        </button>
      </div>
    </form>
  );
}
