import { useAuth } from "../context/AuthContext";
import AdminDashboardPage from "./AdminDashboardPage";
import ParentDashboardPage from "./ParentDashboardPage";
import StudentDashboardPage from "./StudentDashboardPage";
import TeacherDashboardPage from "./TeacherDashboardPage";

// /dashboard opens the dashboard of the logged-in user's role (R3 / F3).
// The backend checks the role again, so a user can never load another role's data.
const DASHBOARDS = {
  student: StudentDashboardPage,
  teacher: TeacherDashboardPage,
  parent: ParentDashboardPage,
  admin: AdminDashboardPage,
};

export default function DashboardPage() {
  const { user } = useAuth();
  const Dashboard = DASHBOARDS[user.role];
  return <Dashboard />;
}
