import { apiRequest } from "./api";

// Admin: feedback quality (F14)

export function getSummary() {
  return apiRequest("/admin/feedback/summary");
}

// view = "needs_check", "negative", "hidden" or "all"
export function getReviews(view, teacherId) {
  return apiRequest("/admin/feedback/reviews?view=" + view + (teacherId ? "&teacher_id=" + teacherId : ""));
}

// action = "keep" or "hide". The review's updated_at tells the server which version the admin has read
export function decide(review, action, reason) {
  return apiRequest("/admin/feedback/reviews/" + review.id + "/decision", "POST", {
    action,
    reason,
    seen_updated_at: review.updated_at,
  });
}
