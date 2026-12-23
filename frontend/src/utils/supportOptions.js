export const CATEGORIES = [
  { value: "website", label: "Website problem", icon: "sparkle" },
  { value: "account", label: "Account or login", icon: "user" },
  { value: "payment", label: "Payment", icon: "wallet" },
  { value: "class", label: "Class or schedule", icon: "calendar" },
  { value: "tutor", label: "Tutor or student", icon: "users" },
  { value: "other", label: "Something else", icon: "message" },
];

export const STATUSES = [
  { value: "open", label: "Open", badge: "is-pending" },
  { value: "in_progress", label: "In progress", badge: "is-primary" },
  { value: "resolved", label: "Resolved", badge: "is-approved" },
];

export function categoryOf(value) {
  return CATEGORIES.find((category) => category.value === value) || CATEGORIES[CATEGORIES.length - 1];
}

export function statusOf(value) {
  return STATUSES.find((status) => status.value === value) || STATUSES[0];
}

export const MAX_FILES = 5;
export const MAX_FILE_MB = 5;
const ALLOWED_EXTENSIONS = [".pdf", ".png", ".jpg", ".jpeg"];

export function checkFiles(files) {
  if (files.length > MAX_FILES) return `You can attach at most ${MAX_FILES} files.`;
  for (const file of files) {
    const name = file.name.toLowerCase();
    if (!ALLOWED_EXTENSIONS.some((extension) => name.endsWith(extension))) {
      return "Only PDF, PNG and JPG files are allowed.";
    }
    if (file.size > MAX_FILE_MB * 1024 * 1024) return `Each file must be ${MAX_FILE_MB} MB or smaller.`;
  }
  return "";
}
