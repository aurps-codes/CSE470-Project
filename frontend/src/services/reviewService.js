import { apiRequest } from "./api";

// Teacher reviews (F10)

// A teacher's profile: average rating, star counts, all reviews, and whether I can review
export function getTeacherReviews(teacherId) {
  return apiRequest("/reviews/teachers/" + teacherId);
}

// Student: the teachers I have had classes with, and my review of each
export function getMyTeachers() {
  return apiRequest("/reviews/my-teachers");
}

export function createReview(teacherId, rating, comment) {
  return apiRequest("/reviews", "POST", { teacher_id: teacherId, rating, comment });
}

export function updateReview(reviewId, rating, comment) {
  return apiRequest("/reviews/" + reviewId, "PUT", { rating, comment });
}

export function deleteReview(reviewId) {
  return apiRequest("/reviews/" + reviewId, "DELETE");
}