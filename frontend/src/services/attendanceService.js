import { apiRequest } from "./api";

// Video rooms (R9) and attendance (R20)

export function getAttendance() {
  return apiRequest("/attendance");
}

export function getClassAttendance(classId) {
  return apiRequest("/attendance/" + classId);
}

export function checkIn(classId) {
  return apiRequest("/attendance/" + classId + "/check-in", "POST");
}

export function checkOut(classId) {
  return apiRequest("/attendance/" + classId + "/check-out", "POST");
}

// Returns { domain, room_name, display_name } when the room is open for this user
export function joinRoom(classId) {
  return apiRequest("/rooms/" + classId + "/join", "POST");
}
