// Small formatting helpers used by the dashboards

// 12500 -> "৳12,500" (Bangladeshi Taka)
export function formatTaka(amount) {
  if (amount === null || amount === undefined) return "—";
  return "৳" + Math.round(amount).toLocaleString("en-US");
}

// "2026-12-08T10:00:00Z" -> "8 Dec 2026"
export function formatDate(isoText) {
  return new Date(isoText).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

// "2026-12-08T10:00:00Z" -> "8 Dec"
export function formatShortDate(isoText) {
  return new Date(isoText).toLocaleDateString("en-GB", { day: "numeric", month: "short" });
}

// How long ago something happened, e.g. "just now", "5 min ago", "3 days ago"
export function timeAgo(isoText) {
  const seconds = Math.round((Date.now() - new Date(isoText).getTime()) / 1000);
  if (seconds < 60) return "just now";
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return minutes + " min ago";
  const hours = Math.round(minutes / 60);
  if (hours < 24) return hours + (hours === 1 ? " hour ago" : " hours ago");
  const days = Math.round(hours / 24);
  if (days < 30) return days + (days === 1 ? " day ago" : " days ago");
  return formatDate(isoText);
}

// "Good morning" / "Good afternoon" / "Good evening" from the user's local time
export function greeting() {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning";
  if (hour < 17) return "Good afternoon";
  return "Good evening";
}

// "Asir Bin Sayeed" -> "AS"
export function initials(fullName) {
  const parts = fullName.trim().split(/\s+/);
  const first = parts[0] ? parts[0][0] : "";
  const last = parts.length > 1 ? parts[parts.length - 1][0] : "";
  return (first + last).toUpperCase();
}

export function firstName(fullName) {
  return fullName.trim().split(/\s+/)[0];
}

export function todayText() {
  return new Date().toLocaleDateString("en-GB", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}
