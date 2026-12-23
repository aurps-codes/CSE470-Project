import { useEffect, useState } from "react";
import DashboardLayout from "../components/dashboard/DashboardLayout";
import { EmptyState, ErrorBox, Panel, StatCard } from "../components/dashboard/Widgets";
import { TicketRow } from "../components/support/SupportParts";
import * as supportService from "../services/supportService";
import { CATEGORIES, STATUSES } from "../utils/supportOptions";

const STAT_LOOK = {
  open: { icon: "message", tone: "amber", hint: "Waiting for a first answer" },
  in_progress: { icon: "clock", tone: "indigo", hint: "Being worked on" },
  resolved: { icon: "check", tone: "green", hint: "Closed tickets" },
};

export default function AdminSupportPage() {
  const [status, setStatus] = useState("open");
  const [category, setCategory] = useState("");
  const [searchText, setSearchText] = useState("");
  const [search, setSearch] = useState("");
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let ignore = false;
    supportService
      .getAllTickets({ status, category, search })
      .then((result) => {
        if (ignore) return;
        setData(result);
        setError("");
      })
      .catch((err) => {
        if (!ignore) setError(err.message);
      });
    return () => {
      ignore = true;
    };
  }, [status, category, search, reloadKey]);

  function handleSearch(event) {
    event.preventDefault();
    setSearch(searchText.trim());
  }

  function clearFilters() {
    setCategory("");
    setSearchText("");
    setSearch("");
  }

  const counts = data ? data.counts : { open: 0, in_progress: 0, resolved: 0 };
  const total = counts.open + counts.in_progress + counts.resolved;
  const filtered = category !== "" || search !== "";

  return (
    <DashboardLayout title="Support tickets" subtitle="Problems reported by students, teachers and parents">
      <div className="tn-stats">
        {STATUSES.map((item) => (
          <button
            key={item.value}
            type="button"
            className={"tn-stat-button" + (status === item.value ? " is-active" : "")}
            onClick={() => setStatus(item.value)}
          >
            <StatCard
              icon={STAT_LOOK[item.value].icon}
              tone={STAT_LOOK[item.value].tone}
              label={item.label}
              value={counts[item.value]}
              hint={STAT_LOOK[item.value].hint}
            />
          </button>
        ))}
        <button
          type="button"
          className={"tn-stat-button" + (status === "" ? " is-active" : "")}
          onClick={() => setStatus("")}
        >
          <StatCard icon="list" tone="slate" label="All tickets" value={total} hint="Every status" />
        </button>
      </div>

      <Panel
        title={status ? STATUSES.find((item) => item.value === status).label + " tickets" : "All tickets"}
        subtitle="Newest activity first · tickets with new messages are marked with a dot"
      >
        <div className="tn-filter-bar">
          <select
            className="tn-input tn-select"
            value={category}
            onChange={(event) => setCategory(event.target.value)}
            aria-label="Category"
          >
            <option value="">All categories</option>
            {CATEGORIES.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
          <form onSubmit={handleSearch} className="tn-inline-form" style={{ flex: 1, margin: 0 }}>
            <input
              type="search"
              className="tn-input"
              placeholder="Search by subject, name or email"
              value={searchText}
              onChange={(event) => setSearchText(event.target.value)}
            />
            <button type="submit" className="tn-button is-ghost">
              Search
            </button>
          </form>
          {filtered && (
            <button type="button" className="tn-link" onClick={clearFilters}>
              Clear filters
            </button>
          )}
        </div>

        {error && !data ? (
          <ErrorBox message={error} onRetry={() => setReloadKey(reloadKey + 1)} />
        ) : data === null ? (
          <p className="tn-row-sub">Loading...</p>
        ) : data.tickets.length === 0 ? (
          <EmptyState
            icon={filtered ? "search" : "check"}
            title={filtered ? "No matching tickets" : "All caught up"}
            text={filtered ? "Try another category or search." : "There are no tickets with this status."}
          />
        ) : (
          <div className="tn-list">
            {data.tickets.map((ticket) => (
              <TicketRow key={ticket.id} ticket={ticket} showUser />
            ))}
          </div>
        )}
      </Panel>
    </DashboardLayout>
  );
}
