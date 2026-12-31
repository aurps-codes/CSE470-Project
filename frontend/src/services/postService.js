import { apiRequest } from "./api";

// Dropdown choices (class levels, days, time slots)
export function getOptions() {
  return apiRequest("/posts/options");
}

export function createPost(data) {
  return apiRequest("/posts", "POST", data);
}

// postType is "student", "teacher" or "" (both).
// filters (F6): { subject, min_amount, max_amount, involved }, empty ones are not sent
export function getPosts(postType, skip, limit, filters = {}) {
  const params = new URLSearchParams({ skip: skip, limit: limit });
  if (postType) {
    params.set("post_type", postType);
  }
  Object.entries(filters).forEach(([name, value]) => {
    if (value) {
      params.set(name, value);
    }
  });
  return apiRequest("/posts?" + params.toString());
}

// Matching (F6). Each returns the updated post.
export function applyToPost(postId) {
  return apiRequest("/posts/" + postId + "/apply", "POST");
}

export function acceptPost(postId) {
  return apiRequest("/posts/" + postId + "/accept", "POST");
}

export function declinePost(postId) {
  return apiRequest("/posts/" + postId + "/decline", "POST");
}

export function getMyPosts() {
  return apiRequest("/posts/mine");
}

// Matched tuitions of the logged-in student or teacher (F6)
export function getMatchedPosts() {
  return apiRequest("/posts/matched");
}

export function deletePost(postId) {
  return apiRequest("/posts/" + postId, "DELETE");
}
