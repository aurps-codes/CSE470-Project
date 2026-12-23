import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import DashboardLayout from "../components/dashboard/DashboardLayout";
import { EmptyState, ErrorBox, Panel } from "../components/dashboard/Widgets";
import { useAuth } from "../context/AuthContext";
import * as attendanceService from "../services/attendanceService";
import { ATTENDANCE_BADGES, classDay } from "../utils/classTime";

// Every class with its attendance (R20), and the way into each video room (R9)
export default function AttendancePage() {
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  const load = useCallback(() => {
    attendanceService
      .getAttendance()
      .then((result) => {
        setData(result);
        setError("");
      })
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const summary = data?.summary;

  return (
    <DashboardLayout title="Attendance" subtitle="Classes of the last 60 days and the next 30">
      {error && <ErrorBox message={error} onRetry={load} />}

      {data && (
        <Panel
          title="Classes"
          subtitle={`${summary.completed} completed · ${summary.incomplete} incomplete · ${summary.missed} missed · ${summary.upcoming} upcoming`}
        >
          {data.classes.length === 0 ? (
            <EmptyState icon="calendar" title="No classes yet" text="Classes appear here once a teacher schedules them." />
          ) : (
            <div className="tn-list">
              {data.classes.map((item) => (
                <div key={item.lesson.id} className="tn-row">
                  <div className="tn-row-main">
                    <div className="tn-row-title">
                      {item.lesson.subject} · {classDay(item.lesson.start_at)}, {item.lesson.local_start} - {item.lesson.local_end}
                    </div>
                    <div className="tn-row-sub">
                      {user.role === "teacher"
                        ? `With ${item.lesson.student_name}`
                        : `Teacher: ${item.lesson.teacher_name}`}
                      {user.role === "parent" && ` · Child: ${item.lesson.student_name}`}
                    </div>
                  </div>
                  <div className="tn-row-end" style={{ display: "flex", gap: 12, alignItems: "center" }}>
                    <span className={"tn-badge " + ATTENDANCE_BADGES[item.status].className}>
                      {ATTENDANCE_BADGES[item.status].text}
                    </span>
                    <Link to={"/classes/" + item.lesson.id} className="tn-button is-ghost">
                      {item.can_join ? "Join class" : "View"}
                    </Link>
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
