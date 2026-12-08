import { apiRequest } from "./api";

export function getStudentDashboard() {
  return apiRequest("/dashboard/student");
}

export function linkParent(parentEmail) {
  return apiRequest("/dashboard/student/parents", "POST", { parent_email: parentEmail });
}

export function unlinkParent(parentId) {
  return apiRequest("/dashboard/student/parents/" + parentId, "DELETE");
}

export function getTeacherDashboard() {
  return apiRequest("/dashboard/teacher");
}

export function getParentDashboard() {
  return apiRequest("/dashboard/parent");
}
