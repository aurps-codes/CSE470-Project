// Class times are shown in Bangladesh time, like the class calendar (R18)

export function clockTime(isoText) {
  return new Date(isoText).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "Asia/Dhaka" });
}

export function classDay(isoText) {
  return new Date(isoText).toLocaleDateString("en-GB", {
    weekday: "short",
    day: "numeric",
    month: "short",
    timeZone: "Asia/Dhaka",
  });
}

export const ATTENDANCE_BADGES = {
  upcoming: { text: "Upcoming", className: "is-pending" },
  open: { text: "Open now", className: "is-pending" },
  completed: { text: "Completed", className: "is-approved" },
  incomplete: { text: "Incomplete", className: "is-rejected" },
  missed: { text: "Missed", className: "is-rejected" },
};
