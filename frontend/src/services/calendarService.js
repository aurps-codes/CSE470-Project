import { apiRequest, downloadFile } from "./api";

// Class scheduling (F18). All dates and times are Bangladesh time.

// Classes and public holidays between two dates ("YYYY-MM-DD", both included)
export function getCalendar(start, end) {
  return apiRequest("/calendar?start=" + start + "&end=" + end);
}

// Teacher. data = { student_email, subject, first_date, start_time, duration_minutes, weeks, skip_holidays, note }
// "check" saves nothing: it shows every week with ok / holiday / conflict
export function checkSchedule(data) {
  return apiRequest("/calendar/schedules/check", "POST", data);
}

export function createSchedule(data) {
  return apiRequest("/calendar/schedules", "POST", data);
}

// Student: accept or decline all classes of a new schedule
export function answerSchedule(seriesId, accept, reason) {
  return apiRequest("/calendar/schedules/" + seriesId + "/answer", "POST", { accept, reason });
}

// Teacher: remove a schedule, or take back one the student has not accepted
export function deleteSchedule(seriesId) {
  return apiRequest("/calendar/schedules/" + seriesId, "DELETE");
}

// Public holidays of one year, from NagerAPI (through our backend)
export function getHolidays(year) {
  return apiRequest("/calendar/holidays?year=" + year);
}

// All upcoming classes as one calendar file (.ics) for Google Calendar, Outlook or a phone
export function downloadCalendarFile() {
  return downloadFile("/calendar/export.ics", "tutornest-classes.ics");
}

// "2027-01-15T11:00:00Z" -> "20270115T110000Z" (the time format Google Calendar links use)
function googleTime(isoText) {
  return new Date(isoText).toISOString().replace(/[-:]/g, "").replace(/\.\d{3}/, "");
}

// A link that opens Google Calendar with this class filled in (the user presses Save there)
export function googleCalendarLink(classItem, otherPersonName) {
  const params = new URLSearchParams({
    action: "TEMPLATE",
    text: classItem.subject + " class with " + otherPersonName,
    dates: googleTime(classItem.start_at) + "/" + googleTime(classItem.end_at),
    details: "TutorNest class " + classItem.class_number + " of " + classItem.series_size + (classItem.note ? ". " + classItem.note : ""),
  });
  return "https://calendar.google.com/calendar/render?" + params.toString();
}