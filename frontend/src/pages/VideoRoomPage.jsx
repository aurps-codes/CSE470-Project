import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import DashboardLayout from "../components/dashboard/DashboardLayout";
import { EmptyState, ErrorBox, Panel } from "../components/dashboard/Widgets";
import JitsiMeeting from "../components/JitsiMeeting";
import { useAuth } from "../context/AuthContext";
import * as attendanceService from "../services/attendanceService";
import { ATTENDANCE_BADGES, classDay, clockTime } from "../utils/classTime";

const REFRESH_MS = 20000; // shows the other person's check-in and opens buttons on time

// One class: the video room (R9) next to check-in / check-out (R20)
export default function VideoRoomPage() {
  const { classId } = useParams();
  const { user } = useAuth();
  const [item, setItem] = useState(null);
  const [room, setRoom] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    attendanceService
      .getClassAttendance(classId)
      .then(setItem)
      .catch((err) => setError(err.message));
  }, [classId]);

  useEffect(() => {
    load();
    const timer = setInterval(load, REFRESH_MS);
    return () => clearInterval(timer);
  }, [load]);

  const leaveRoom = useCallback(() => setRoom(null), []);

  async function run(action) {
    setError("");
    setBusy(true);
    try {
      await action();
    } catch (err) {
      setError(err.message);
    }
    setBusy(false);
  }

  if (!item) {
    return (
      <DashboardLayout title="Class room">
        {error ? <ErrorBox message={error} onRetry={load} /> : <p className="tn-row-sub">Loading...</p>}
      </DashboardLayout>
    );
  }

  const lesson = item.lesson;
  const subtitle = `${classDay(lesson.start_at)} · ${lesson.local_start} - ${lesson.local_end} · ${lesson.teacher_name} with ${lesson.student_name}`;
  const isCancelled = lesson.status === "cancelled"; // F16
  const isAccepted = lesson.status === "scheduled" || isCancelled; // the student has to accept new classes (F18)
  let badge = ATTENDANCE_BADGES[item.status];
  if (isCancelled) badge = { text: "Cancelled", className: "is-rejected" };
  if (!isAccepted) badge = { text: "Not accepted", className: "is-pending" };

  return (
    <DashboardLayout
      title={lesson.subject + " class"}
      subtitle={subtitle}
      actions={
        <Link to="/attendance" className="tn-button is-ghost">
          All classes
        </Link>
      }
    >
      {error && <div className="tn-alert is-error">{error}</div>}

      <div className="tn-grid">
        <Panel
          className="tn-span-8"
          title="Video room"
          subtitle="Screen sharing and chat are in the toolbar at the bottom of the call"
        >
          {isCancelled ? (
            <EmptyState icon="x" title="This class is cancelled" text={`Reason: ${lesson.cancel_reason}`} />
          ) : !isAccepted ? (
            <EmptyState icon="clock" title="The student has not accepted this class" text="New classes wait on the calendar page." />
          ) : user.role === "parent" ? (
            <EmptyState icon="video" title="Only the teacher and student can join" text="You can follow the attendance here." />
          ) : room ? (
            <>
              <JitsiMeeting room={room} subject={lesson.subject} onLeave={leaveRoom} />
              <div style={{ display: "flex", gap: 12, marginTop: 10, flexWrap: "wrap" }}>
                <button type="button" className="tn-button is-ghost" onClick={leaveRoom}>
                  Leave the room
                </button>
                <a className="tn-link" href={`https://${room.domain}/${room.room_name}`} target="_blank" rel="noreferrer">
                  Call cutting off? Open it in a new tab
                </a>
              </div>
            </>
          ) : (
            <EmptyState
              icon="video"
              title={item.can_join ? "Your room is ready" : "The room is closed"}
              text={
                item.can_join
                  ? "Your browser will ask to use the camera and microphone."
                  : `It opens at ${clockTime(item.join_opens_at)} on ${classDay(item.join_opens_at)}.`
              }
              action={
                <button
                  type="button"
                  className="tn-button is-primary"
                  disabled={busy || !item.can_join}
                  onClick={() => run(async () => setRoom(await attendanceService.joinRoom(classId)))}
                >
                  Join video class
                </button>
              }
            />
          )}
        </Panel>

        <Panel className="tn-span-4" title="Attendance" subtitle="Completed when both check in and check out">
          <p>
            <span className={"tn-badge " + badge.className}>{badge.text}</span>
          </p>
          <table className="tn-table">
            <thead>
              <tr>
                <th></th>
                <th>In</th>
                <th>Out</th>
              </tr>
            </thead>
            <tbody>
              {["teacher", "student"].map((role) => (
                <tr key={role}>
                  <td>{role === "teacher" ? lesson.teacher_name : lesson.student_name}</td>
                  <td>{item[role + "_check_in"] ? clockTime(item[role + "_check_in"]) : "-"}</td>
                  <td>{item[role + "_check_out"] ? clockTime(item[role + "_check_out"]) : "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>

          {user.role !== "parent" && (
            <div style={{ display: "flex", gap: 10, marginTop: 14 }}>
              <button
                type="button"
                className="tn-button is-primary"
                disabled={busy || !item.can_check_in}
                onClick={() => run(async () => setItem(await attendanceService.checkIn(classId)))}
              >
                Check in
              </button>
              <button
                type="button"
                className="tn-button is-ghost"
                disabled={busy || !item.can_check_out}
                onClick={() => run(async () => setItem(await attendanceService.checkOut(classId)))}
              >
                Check out
              </button>
            </div>
          )}
          <p className="tn-row-sub">
            Check-out opens at {clockTime(item.check_out_opens_at)}, near the end of the class.
          </p>
          {user.role === "student" && item.student_check_in && (
            <Link className="tn-link" to={"/teachers/" + lesson.teacher_id}>
              Rate {lesson.teacher_name}
            </Link>
          )}
        </Panel>
      </div>
    </DashboardLayout>
  );
}
