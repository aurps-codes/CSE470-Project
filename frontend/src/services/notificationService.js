import { apiRequest } from "./api";

// Notification center (R19)

export function getNotifications() {
  return apiRequest("/notifications");
}

export function getUnreadCount() {
  return apiRequest("/notifications/unread-count");
}

export function markRead(id) {
  return apiRequest("/notifications/" + id + "/read", "POST");
}

export function markAllRead() {
  return apiRequest("/notifications/read-all", "POST");
}
