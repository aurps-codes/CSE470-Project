import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import DashboardLayout from "../components/dashboard/DashboardLayout";
import { EmptyState, Panel } from "../components/dashboard/Widgets";
import StarRating from "../components/StarRating";
import * as reviewService from "../services/reviewService";

// Student: every teacher I have had a class with, and my rating of each (R10 / F10)
export default function MyTeachersPage() {
  const [teachers, setTeachers] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    reviewService
      .getMyTeachers()
      .then(setTeachers)
      .catch((err) => setError(err.message));
  }, []);

  return (
    <DashboardLayout title="Rate teachers" subtitle="Your reviews are anonymous. Only the admin can see who wrote one.">
      <Panel title="My teachers" subtitle="You can rate a teacher after you have checked in to a class with them">
        {error && <div className="tn-alert is-error">{error}</div>}
        {teachers === null ? (
          !error && <p className="tn-row-sub">Loading...</p>
        ) : teachers.length === 0 ? (
          <EmptyState icon="star" title="No teachers to rate yet" text="Teachers appear here after your first class with them." />
        ) : (
          <div className="tn-list">
            {teachers.map((teacher) => (
              <TeacherRow key={teacher.teacher_id} teacher={teacher} />
            ))}
          </div>
        )}
      </Panel>
    </DashboardLayout>
  );
}

function TeacherRow({ teacher }) {
  const review = teacher.my_review;
  const classes = `${teacher.classes_taken} class${teacher.classes_taken === 1 ? "" : "es"} so far`;
  const average = teacher.average_rating === null ? "no ratings yet" : `${teacher.average_rating} average from ${teacher.review_count}`;

  return (
    <div className="tn-row" style={{ flexWrap: "wrap" }}>
      <div className="tn-row-main">
        <div className="tn-row-title">{teacher.teacher_name}</div>
        <div className="tn-row-sub">
          {teacher.subjects.join(", ")} · {classes} · {average}
        </div>
        {!review && !teacher.can_review && (
          <div className="tn-row-sub">
            You have not checked in to a class yet. Check in on the <Link to="/attendance" className="tn-link">Attendance</Link> page
            during the next class.
          </div>
        )}
      </div>
      <div className="tn-row-end" style={{ display: "flex", gap: 10, alignItems: "center" }}>
        {review && !review.is_hidden && <StarRating value={review.rating} />}
        {review && review.is_hidden && <span className="tn-badge is-rejected">Removed</span>}
        <Link
          to={"/teachers/" + teacher.teacher_id}
          className={"tn-button " + (teacher.can_review ? "is-primary" : "is-ghost")}
        >
          {teacher.can_review ? "Rate" : review ? "My review" : "Profile"}
        </Link>
      </div>
    </div>
  );
}
