import { apiRequest } from "./api";

// ----- One dashboard per role (R3 / F3) -----

export function getStudentDashboard() {
  return apiRequest("/dashboard/student");
}

export function getTeacherDashboard() {
  return apiRequest("/dashboard/teacher");
}

export function getParentDashboard() {
  return apiRequest("/dashboard/parent");
}

export function getAdminDashboard() {
  return apiRequest("/dashboard/admin");
}

// ----- A student shares their dashboard with a parent -----

export function linkParent(parentEmail) {
  return apiRequest("/dashboard/student/parents", "POST", { parent_email: parentEmail });
}

export function unlinkParent(parentId) {
  return apiRequest("/dashboard/student/parents/" + parentId, "DELETE");
}

// ----- Saved posts (students save offers, teachers save requests) -----

export function savePost(postId) {
  return apiRequest("/dashboard/saved/" + postId, "POST");
}

export function unsavePost(postId) {
  return apiRequest("/dashboard/saved/" + postId, "DELETE");
}
