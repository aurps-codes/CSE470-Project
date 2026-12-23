import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import AuthLayout from "../components/AuthLayout";
import FormInput from "../components/FormInput";
import PrimaryButton from "../components/PrimaryButton";
import * as authService from "../services/authService";
import * as referralService from "../services/referralService";
import { colors, styles } from "../styles/theme";
import { formatTaka } from "../utils/format";

const hintStyle = { fontSize: "13px", margin: "-8px 0 16px", color: colors.muted };

export default function RegisterPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("student");
  const [referralCode, setReferralCode] = useState(searchParams.get("ref") || "");
  const [codeCheck, setCodeCheck] = useState({ code: "", referrer: null, error: "" });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const canRefer = role !== "parent";
  const cleanCode = referralCode.replace(/\s+/g, "").toUpperCase();
  const checked = codeCheck.code === cleanCode ? codeCheck : null;

  useEffect(() => {
    if (!cleanCode || !canRefer) return undefined;
    let ignore = false;
    const timer = setTimeout(() => {
      referralService
        .checkCode(cleanCode)
        .then((data) => {
          if (!ignore) setCodeCheck({ code: cleanCode, referrer: data, error: "" });
        })
        .catch((err) => {
          if (!ignore) setCodeCheck({ code: cleanCode, referrer: null, error: err.message });
        });
    }, 400);
    return () => {
      ignore = true;
      clearTimeout(timer);
    };
  }, [cleanCode, canRefer]);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");

    if (canRefer && checked && checked.error) {
      setError("Please fix or remove the referral code.");
      return;
    }

    setLoading(true);

    try {
      await authService.signup(fullName, email, password, role, canRefer ? cleanCode : "");
      navigate("/verify-otp", { state: { email: email, purpose: "signup" } });
    } catch (err) {
      setError(err.message);
    }

    setLoading(false);
  }

  return (
    <AuthLayout subtitle="Create your account">
      <form onSubmit={handleSubmit}>
        {error && <div style={styles.errorBox}>{error}</div>}

        <div style={styles.formGroup}>
          <label style={styles.label}>I am a</label>
          <div style={styles.roleRow}>
            {["student", "teacher", "parent"].map((r) => (
              <button
                type="button"
                key={r}
                style={
                  role === r
                    ? { ...styles.roleButton, ...styles.roleButtonActive }
                    : styles.roleButton
                }
                onClick={() => setRole(r)}
              >
                {r}
              </button>
            ))}
          </div>
        </div>

        <FormInput
          label="Full name"
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
          placeholder="Your name"
        />
        <FormInput
          label="Email"
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="you@example.com"
        />
        <FormInput
          label="Password"
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          placeholder="At least 8 characters"
        />

        {canRefer && (
          <>
            <FormInput
              label="Referral code (optional)"
              value={referralCode}
              onChange={(e) => setReferralCode(e.target.value)}
              placeholder="e.g. RAJE7K2Q"
              maxLength={20}
              required={false}
              extraStyle={{ textTransform: "uppercase", letterSpacing: "1px" }}
            />
            <p style={hintStyle}>
              {!cleanCode ? (
                "Got a code from a friend? You both earn credit after your first payment."
              ) : !checked ? (
                "Checking code..."
              ) : checked.referrer ? (
                <span style={{ color: "#15803d" }}>
                  Code from {checked.referrer.referrer_name}. You will both get{" "}
                  {formatTaka(checked.referrer.credit_amount)} credit after your first payment.
                </span>
              ) : (
                <span style={{ color: colors.errorText }}>{checked.error}</span>
              )}
            </p>
          </>
        )}

        <PrimaryButton
          text={loading ? "Sending code..." : "Sign up"}
          disabled={loading}
        />

        <p style={styles.switchText}>
          Already have an account?{" "}
          <Link to="/login" style={styles.link}>
            Log in
          </Link>
        </p>
      </form>
    </AuthLayout>
  );
}