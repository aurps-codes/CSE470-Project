import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import DashboardLayout from "../components/dashboard/DashboardLayout";
import { EmptyState, ErrorBox, Panel } from "../components/dashboard/Widgets";
import ReviewForm from "../components/ReviewForm";
import StarRating from "../components/StarRating";
import { useAuth } from "../context/AuthContext";
import * as reviewService from "../services/reviewService";
import { formatDate } from "../utils/format";

// A teacher's profile with their average rating and all reviews (R10 / F10).
// /teachers/me shows a teacher their own reviews.
export default function TutorProfilePage() {
  const { teacherId } = useParams();
  const { user } = useAuth();
  const id = teacherId === "me" ? user.id : teacherId;

  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [reloadCount, setReloadCount] = useState(0); // add 1 to load the profile again

  useEffect(() => {
    let ignore = false; // stops a slow, old answer from overwriting a newer one
    reviewService
      .getTeacherReviews(id)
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
  }, [id, reloadCount]);

  function reload() {
    setReloadCount((count) => count + 1);
  }

  if (error && !data) {
    return (
      <DashboardLayout title="Teacher profile">
        <ErrorBox message={error} onRetry={reload} />
      </DashboardLayout>
    );
  }
  if (data === null || data.teacher_id !== id) {
    return (
      <DashboardLayout title="Teacher profile">
        <p className="tn-row-sub">Loading...</p>
      </DashboardLayout>
    );
  }

  const isOwnProfile = user.id === data.teacher_id;
  const otherReviews = data.reviews.filter((review) => !review.is_mine);

  return (
    <DashboardLayout
      title={isOwnProfile ? "My reviews" : data.teacher_name}
      subtitle={isOwnProfile ? "What your students say about your classes" : "Teacher profile and student reviews"}
    >
      <div className="tn-grid">
        <div className="tn-span-4 tn-stack">
          <RatingSummary data={data} />
        </div>

        <div className="tn-span-8 tn-stack">
          {user.role === "student" && (
            <Panel title={data.my_review ? "Your review" : `Rate ${data.teacher_name}`}>
              {data.my_review || data.can_review ? (
                // The key makes the form start fresh after the review is saved or deleted
                <ReviewForm
                  key={data.my_review ? data.my_review.id + data.my_review.rating : "new"}
                  teacherId={data.teacher_id}
                  myReview={data.my_review}
                  onChange={reload}
                />
              ) : (
                <p className="tn-row-sub" style={{ margin: 0 }}>
                  {data.review_rule}
                </p>
              )}
            </Panel>
          )}

          <Panel title="Student reviews" subtitle={`${data.review_count} review${data.review_count === 1 ? "" : "s"}`}>
            {otherReviews.length === 0 ? (
              <EmptyState
                icon="star"
                title={data.my_review ? "No other reviews yet" : "No reviews yet"}
                text={isOwnProfile ? "Reviews from your students will appear here." : "Students can rate this teacher after their first class."}
              />
            ) : (
              <div className="tn-list">
                {otherReviews.map((review) => (
                  <ReviewItem key={review.id} review={review} />
                ))}
              </div>
            )}
          </Panel>
        </div>
      </div>
    </DashboardLayout>
  );
}

function RatingSummary({ data }) {
  const biggest = Math.max(1, ...data.star_counts.map((row) => row.count));
  return (
    <Panel title="Rating">
      <div style={{ display: "flex", alignItems: "center", gap: 14, marginBottom: 14 }}>
        <div style={{ fontSize: 44, fontWeight: 800, lineHeight: 1 }}>
          {data.average_rating === null ? "–" : data.average_rating.toFixed(1)}
        </div>
        <div>
          <StarRating value={data.average_rating || 0} size={22} />
          <div className="tn-row-sub">
            {data.review_count === 0 ? "No ratings yet" : `from ${data.review_count} review${data.review_count === 1 ? "" : "s"}`}
          </div>
        </div>
      </div>

      {data.star_counts.map((row) => (
        <div key={row.stars} className="tn-hbar">
          <div className="tn-hbar-top">
            <span>{row.stars} star{row.stars === 1 ? "" : "s"}</span>
            <span className="tn-row-sub" style={{ marginTop: 0 }}>
              {row.count}
            </span>
          </div>
          <div className="tn-hbar-track">
            <div className="tn-hbar-fill" style={{ width: `${(row.count / biggest) * 100}%`, background: "#f59e0b" }} />
          </div>
        </div>
      ))}

      <h3 style={{ fontSize: 14, margin: "18px 0 8px" }}>Verified subjects</h3>
      {data.verified_subjects.length === 0 ? (
        <p className="tn-row-sub" style={{ margin: 0 }}>
          No verified subjects yet
        </p>
      ) : (
        <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
          {data.verified_subjects.map((subject) => (
            <span key={subject} className="tn-badge is-approved">
              {subject}
            </span>
          ))}
        </div>
      )}
    </Panel>
  );
}

function ReviewItem({ review }) {
  return (
    <div className="tn-row" style={{ alignItems: "flex-start" }}>
      <div className="tn-row-main">
        <div style={{ display: "flex", justifyContent: "space-between", gap: 8, flexWrap: "wrap" }}>
          <strong>{review.student_name}</strong>
          <span className="tn-row-sub" style={{ marginTop: 0 }}>
            {formatDate(review.created_at)}
            {review.updated_at && " (edited)"}
          </span>
        </div>
        <StarRating value={review.rating} />
        {review.comment && <p style={{ margin: "6px 0 0", whiteSpace: "pre-wrap" }}>{review.comment}</p>}
      </div>
    </div>
  );
}