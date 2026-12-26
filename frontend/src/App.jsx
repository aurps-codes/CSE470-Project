import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import ProtectedRoute from "./components/ProtectedRoute";
import RegisterPage from "./pages/RegisterPage";
import LoginPage from "./pages/LoginPage";
import OtpPage from "./pages/OtpPage";
import DashboardPage from "./pages/DashboardPage";
import VerifyCoursePage from "./pages/VerifyCoursePage";
import AdminCourseVerificationPage from "./pages/AdminCourseVerificationPage";
import CreatePostPage from "./pages/CreatePostPage";
import MyPostsPage from "./pages/MyPostsPage";
import PostsPage from "./pages/PostsPage";
import HomeworkPage from "./pages/HomeworkPage";
import CalendarPage from "./pages/CalendarPage";
import TutorProfilePage from "./pages/TutorProfilePage";
import SupportPage from "./pages/SupportPage";
import TicketDetailPage from "./pages/TicketDetailPage";
import AdminSupportPage from "./pages/AdminSupportPage";
import ReferralPage from "./pages/ReferralPage";
import AttendancePage from "./pages/AttendancePage";
import VideoRoomPage from "./pages/VideoRoomPage";
import MyTeachersPage from "./pages/MyTeachersPage";
import SessionPage from "./pages/SessionPage";
import AdminFeedbackPage from "./pages/AdminFeedbackPage";
import ChatWidget from "./components/ChatWidget";

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Navigate to="/login" replace />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/verify-otp" element={<OtpPage />} />
          <Route
            path="/dashboard"
            element={
              <ProtectedRoute>
                <DashboardPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/verify-course"
            element={
              <ProtectedRoute role="teacher">
                <VerifyCoursePage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/course-verifications"
            element={
              <ProtectedRoute role="admin">
                <AdminCourseVerificationPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/posts"
            element={
              <ProtectedRoute>
                <PostsPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/posts/new"
            element={
              <ProtectedRoute role={["student", "teacher"]}>
                <CreatePostPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/my-posts"
            element={
              <ProtectedRoute role={["student", "teacher"]}>
                <MyPostsPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/homework"
            element={
              <ProtectedRoute role={["student", "teacher", "parent"]}>
                <HomeworkPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/support"
            element={
              <ProtectedRoute role={["student", "teacher", "parent"]}>
                <SupportPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/support/:ticketId"
            element={
              <ProtectedRoute>
                <TicketDetailPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/support"
            element={
              <ProtectedRoute role="admin">
                <AdminSupportPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/referrals"
            element={
              <ProtectedRoute role={["student", "teacher"]}>
                <ReferralPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/schedule"
            element={
              <ProtectedRoute role={["student", "teacher", "parent"]}>
                <CalendarPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/attendance"
            element={
              <ProtectedRoute role={["student", "teacher", "parent"]}>
                <AttendancePage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/classes/:classId"
            element={
              <ProtectedRoute role={["student", "teacher", "parent"]}>
                <VideoRoomPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/teachers/:teacherId"
            element={
              <ProtectedRoute>
                <TutorProfilePage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/my-teachers"
            element={
              <ProtectedRoute role="student">
                <MyTeachersPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/classes/:classId/change"
            element={
              <ProtectedRoute role={["student", "teacher"]}>
                <SessionPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/feedback"
            element={
              <ProtectedRoute role="admin">
                <AdminFeedbackPage />
              </ProtectedRoute>
            }
          />
        </Routes>
        <ChatWidget />
      </BrowserRouter>
    </AuthProvider>
  );
}