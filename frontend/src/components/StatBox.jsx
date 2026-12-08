import { styles } from "../styles/theme";

// One number with a label, e.g. "3  My requests"
export default function StatBox({ label, value }) {
  return (
    <div style={styles.statBox}>
      <div style={styles.statValue}>{value}</div>
      <div style={styles.statLabel}>{label}</div>
    </div>
  );
}
