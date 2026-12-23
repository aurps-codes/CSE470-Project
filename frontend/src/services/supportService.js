import { apiRequest, openFile } from "./api";

export function createTicket({ category, subject, description }, files = []) {
  const formData = new FormData();
  formData.append("category", category);
  formData.append("subject", subject);
  formData.append("description", description);
  for (const file of files) {
    formData.append("files", file);
  }
  return apiRequest("/support/tickets", "POST", formData);
}

export function getMyTickets() {
  return apiRequest("/support/tickets/mine");
}

export function getUnreadCount() {
  return apiRequest("/support/tickets/unread-count");
}

export function getTicket(ticketId) {
  return apiRequest("/support/tickets/" + ticketId);
}

export function replyToTicket(ticketId, message, status = null) {
  const body = { message };
  if (status) {
    body.status = status;
  }
  return apiRequest("/support/tickets/" + ticketId + "/replies", "POST", body);
}

export function updateStatus(ticketId, status) {
  return apiRequest("/support/tickets/" + ticketId + "/status", "PATCH", { status });
}

export function openTicketFile(ticketId, storedName) {
  return openFile("/support/tickets/" + ticketId + "/files/" + storedName);
}

export function getAllTickets({ status, category, search } = {}) {
  const params = new URLSearchParams();
  if (status) params.set("status", status);
  if (category) params.set("category", category);
  if (search) params.set("search", search);
  const query = params.toString();
  return apiRequest("/support/tickets" + (query ? "?" + query : ""));
}
