import { apiRequest, openFile } from "./api";

// Homework (F2). The server decides what each role sees:
// a teacher the homework they assigned, a student their own, a parent their children's.

export function getHomework() {
  return apiRequest("/homework");
}

// Files cannot be sent as JSON, so the text and the files go together as FormData
// (a "form with files"), the same way as in "Verify a Course".
function buildForm(fields, files) {
  const formData = new FormData();
  for (const name in fields) {
    formData.append(name, fields[name]);
  }
  for (const file of files) {
    formData.append("files", file);
  }
  return formData;
}

// Teacher: data = { student_email, title, description, due_date, max_score }; files are optional
export function assignHomework(data, files = []) {
  return apiRequest("/homework", "POST", buildForm(data, files));
}

// Student: the answer text and the files are both optional, but one of them is needed
export function submitAnswer(homeworkId, answer, files = []) {
  return apiRequest("/homework/" + homeworkId + "/submit", "POST", buildForm({ answer }, files));
}

// Attached files need the login token, so they are opened with openFile (new tab)
export function openHomeworkFile(homeworkId, storedName) {
  return openFile("/homework/" + homeworkId + "/files/" + storedName);
}

// Teacher
export function markHomework(homeworkId, score, feedback) {
  return apiRequest("/homework/" + homeworkId + "/mark", "POST", { score, feedback });
}

export function deleteHomework(homeworkId) {
  return apiRequest("/homework/" + homeworkId, "DELETE");
}
