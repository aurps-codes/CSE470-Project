import { apiRequest } from "./api";

// AI chatbot (F12)

export function sendMessage(message) {
  return apiRequest("/chatbot/message", "POST", { message });
}

export function getHistory() {
  return apiRequest("/chatbot/history");
}

export function clearHistory() {
  return apiRequest("/chatbot/history", "DELETE");
}
