import { NavLink } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { styles } from "../styles/theme";

const TABS = [
  { to: "/posts", label: "All Posts" },
  { to: "/my-posts", label: "My Posts" },
  { to: "/matched", label: "Matched Tuitions" },
];

// Switches between the three post pages. Parents and the admin only have "All Posts".
export default function PostTabs() {
  const { user } = useAuth();
  if (user.role !== "student" && user.role !== "teacher") {
    return null;
  }

  return (
    <div style={styles.tabRow}>
      {TABS.map((tab) => (
        <NavLink
          key={tab.to}
          to={tab.to}
          end
          style={({ isActive }) => ({
            ...styles.roleButton,
            ...styles.pageTab,
            ...(isActive ? styles.roleButtonActive : {}),
          })}
        >
          {tab.label}
        </NavLink>
      ))}
    </div>
  );
}
