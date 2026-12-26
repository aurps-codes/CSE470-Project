import { apiRequest } from "./api";

// Cancel or reschedule a class, and the reliability score (F16)

// My score and the reschedule requests that are waiting
export function getOverview() {
  return apiRequest("/sessions/overview");
}

// What I can do with this class right now
export function getOptions(classId) {
  return apiRequest("/sessions/" + classId + "/options");
}

export function cancelClass(classId, reason) {
  return apiRequest("/sessions/" + classId + "/cancel", "POST", { reason });
}

// newDate = "YYYY-MM-DD", newTime = "HH:MM", both Bangladesh time
export function requestReschedule(classId, newDate, newTime, reason) {
  return apiRequest("/sessions/" + classId + "/reschedule", "POST", { new_date: newDate, new_time: newTime, reason });
}

export function answerReschedule(classId, accept) {
  return apiRequest("/sessions/" + classId + "/reschedule/answer", "POST", { accept });
}

export function withdrawReschedule(classId) {
  return apiRequest("/sessions/" + classId + "/reschedule", "DELETE");
}
