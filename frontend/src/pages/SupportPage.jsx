import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import DashboardLayout from "../components/dashboard/DashboardLayout";
import Icon from "../components/dashboard/Icon";
import { EmptyState, ErrorBox, Panel } from "../components/dashboard/Widgets";
import { TicketRow } from "../components/support/SupportParts";
import * as supportService from "../services/supportService";
import { CATEGORIES, STATUSES, checkFiles } from "../utils/supportOptions";

const WIDE = { width: "100%" };
const EMPTY_FORM = { category: "", subject: "", description: "" };

export default function SupportPage() {
  const [tickets, setTickets] = useState(null);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState("all");

  function load() {
    return supportService
      .getMyTickets()
      .then((data) => {
        setTickets(data);
        setError("");
      })
      .catch((err) => setError(err.message));
  }

  useEffect(() => {
    let ignore = false;
    supportService
      .getMyTickets()
      .then((data) => {
        if (!ignore) setTickets(data);
      })
      .catch((err) => {
        if (!ignore) setError(err.message);
      });
    return () => {
      ignore = true;
    };
  }, []);

  const visible = tickets ? tickets.filter((ticket) => filter === "all" || ticket.status === filter) : [];
  const countFor = (status) => (tickets ? tickets.filter((ticket) => ticket.status === status).length : 0);

  return (
    <DashboardLayout title="Help & support" subtitle="Report a problem to the TutorNest admin and follow the replies">
      <div className="tn-grid">
        <div className="tn-span-5">
          <NewTicketForm />
        </div>

        <Panel className="tn-span-7" title="My tickets" subtitle="Newest activity first">
          {error && !tickets ? (
            <ErrorBox message={error} onRetry={load} />
          ) : tickets === null ? (
            <p className="tn-row-sub">Loading...</p>
          ) : tickets.length === 0 ? (
            <EmptyState
              icon="message"
              title="No tickets yet"
              text="If something is not working, describe it in the form and the admin will get back to you."
            />
          ) : (
            <>
              <div className="tn-tabs">
                <button
                  type="button"
                  className={"tn-tab" + (filter === "all" ? " is-active" : "")}
                  onClick={() => setFilter("all")}
                >
                  All ({tickets.length})
                </button>
                {STATUSES.map((status) => (
                  <button
                    key={status.value}
                    type="button"
                    className={"tn-tab" + (filter === status.value ? " is-active" : "")}
                    onClick={() => setFilter(status.value)}
                  >
                    {status.label} ({countFor(status.value)})
                  </button>
                ))}
              </div>
              {visible.length === 0 ? (
                <EmptyState icon="check" title="Nothing here" text="No tickets with this status." />
              ) : (
                <div className="tn-list">
                  {visible.map((ticket) => (
                    <TicketRow key={ticket.id} ticket={ticket} />
                  ))}
                </div>
              )}
            </>
          )}
        </Panel>
      </div>
    </DashboardLayout>
  );
}

function NewTicketForm() {
  const navigate = useNavigate();
  const [form, setForm] = useState(EMPTY_FORM);
  const [files, setFiles] = useState([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  function setField(name) {
    return (event) => setForm({ ...form, [name]: event.target.value });
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");

    if (!form.category) {
      setError("Please choose what the problem is about.");
      return;
    }
    const fileError = checkFiles(files);
    if (fileError) {
      setError(fileError);
      return;
    }

    setBusy(true);
    try {
      const ticket = await supportService.createTicket(form, files);
      navigate("/support/" + ticket.id);
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <Panel title="Report a problem" subtitle="The admin usually replies within a day">
      {error && <div className="tn-alert is-error">{error}</div>}

      <form onSubmit={handleSubmit}>
        <div className="tn-field">
          <span className="tn-field-label">What is it about?</span>
          <div className="tn-category-grid">
            {CATEGORIES.map((category) => (
              <button
                key={category.value}
                type="button"
                className={"tn-category-option" + (form.category === category.value ? " is-active" : "")}
                aria-pressed={form.category === category.value}
                onClick={() => setForm({ ...form, category: category.value })}
              >
                <Icon name={category.icon} size={16} />
                {category.label}
              </button>
            ))}
          </div>
        </div>

        <label className="tn-field">
          <span className="tn-field-label">Subject</span>
          <input
            className="tn-input"
            style={WIDE}
            value={form.subject}
            onChange={setField("subject")}
            minLength={5}
            maxLength={120}
            placeholder="e.g. Payment page keeps loading"
            required
          />
        </label>

        <label className="tn-field">
          <span className="tn-field-label">Describe the problem</span>
          <textarea
            className="tn-input"
            style={WIDE}
            rows={6}
            value={form.description}
            onChange={setField("description")}
            minLength={10}
            maxLength={3000}
            placeholder="What happened, what you expected, and the steps to see it again"
            required
          />
          <span className="tn-row-sub">{form.description.length}/3000</span>
        </label>

        <label className="tn-field">
          <span className="tn-field-label">Screenshots or documents</span>
          <input
            type="file"
            multiple
            accept=".pdf,.png,.jpg,.jpeg"
            className="tn-file-input"
            onChange={(event) => setFiles(Array.from(event.target.files))}
          />
          <span className="tn-row-sub">Optional. PDF, PNG, JPG, up to 5 files, 5 MB each.</span>
        </label>

        <button type="submit" className="tn-button is-primary" disabled={busy}>
          <Icon name="message" size={16} />
          {busy ? "Sending..." : "Send to support"}
        </button>
      </form>
    </Panel>
  );
}
