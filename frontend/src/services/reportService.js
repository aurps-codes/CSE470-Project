import { apiRequest, downloadFile } from "./api";

// Parent progress reports (F17)

// { children: [{id, full_name}], reports: [...] }
export function getReports() {
  return apiRequest("/reports");
}

// period is "current" (this half-month) or "previous". Also emails the report.
export function generateReport(studentId, period) {
  return apiRequest("/reports/generate", "POST", { student_id: studentId, period: period });
}

export function emailReport(reportId) {
  return apiRequest("/reports/" + reportId + "/email", "POST");
}

export function downloadReport(report) {
  return downloadFile(
    "/reports/" + report.id + "/pdf",
    "progress-report-" + report.student_name + "-" + report.period_start + ".pdf"
  );
}
