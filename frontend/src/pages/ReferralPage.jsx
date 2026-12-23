import { useEffect, useState } from "react";
import DashboardLayout from "../components/dashboard/DashboardLayout";
import Icon from "../components/dashboard/Icon";
import { DashboardSkeleton, EmptyState, ErrorBox, Panel, StatCard } from "../components/dashboard/Widgets";
import * as referralService from "../services/referralService";
import { formatDate, formatTaka, initials, timeAgo } from "../utils/format";

export default function ReferralPage() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let ignore = false;
    referralService
      .getOverview()
      .then((result) => {
        if (ignore) return;
        setData(result);
        setError("");
      })
      .catch((err) => {
        if (!ignore) setError(err.message);
      });
    return () => {
      ignore = true;
    };
  }, [reloadKey]);

  const subtitle = "Invite friends to TutorNest and earn discount credit together";

  if (error && !data) {
    return (
      <DashboardLayout title="Refer & earn" subtitle={subtitle}>
        <ErrorBox message={error} onRetry={() => setReloadKey(reloadKey + 1)} />
      </DashboardLayout>
    );
  }

  if (!data) {
    return (
      <DashboardLayout title="Refer & earn" subtitle={subtitle}>
        <DashboardSkeleton />
      </DashboardLayout>
    );
  }

  const reward = formatTaka(data.credit_amount);

  return (
    <DashboardLayout title="Refer & earn" subtitle={subtitle}>
      <ShareCard code={data.code} link={data.share_link} reward={reward} />

      <div className="tn-stats">
        <StatCard
          icon="wallet"
          tone="green"
          label="Credit balance"
          value={formatTaka(data.balance)}
          hint="Taken off your next payments"
        />
        <StatCard icon="users" label="Friends joined" value={data.invited} hint="Signed up with your code" />
        <StatCard
          icon="check"
          tone="blue"
          label="Rewards earned"
          value={data.rewarded}
          hint={`${formatTaka(data.total_earned)} earned in total`}
        />
        <StatCard
          icon="clock"
          tone="amber"
          label="Waiting"
          value={data.pending}
          hint="Friends yet to make a first payment"
        />
      </div>

      <div className="tn-grid">
        <Panel className="tn-span-7" title="Your referrals" subtitle="Friends who signed up with your code">
          {data.referrals.length === 0 ? (
            <EmptyState
              icon="link"
              title="No referrals yet"
              text={`Share your code. When a friend makes their first payment, you both get ${reward}.`}
            />
          ) : (
            <div className="tn-list">
              {data.referrals.map((referral) => (
                <div key={referral.id} className="tn-row">
                  <div className="tn-avatar is-small">{initials(referral.referred_name)}</div>
                  <div className="tn-row-main">
                    <div className="tn-row-title">{referral.referred_name}</div>
                    <div className="tn-row-sub">
                      <span className="tn-ticket-role">{referral.referred_role}</span> · joined{" "}
                      {formatDate(referral.created_at)}
                    </div>
                  </div>
                  <div className="tn-row-end">
                    {referral.status === "rewarded" ? (
                      <>
                        <span className="tn-badge is-approved">+{formatTaka(referral.credit_amount)}</span>
                        <div className="tn-row-sub">{timeAgo(referral.rewarded_at)}</div>
                      </>
                    ) : (
                      <>
                        <span className="tn-badge is-pending">Pending</span>
                        <div className="tn-row-sub">Waiting for first payment</div>
                      </>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Panel>

        <div className="tn-span-5 tn-stack">
          {data.referred_by && (
            <ReferredByCard
              referredBy={data.referred_by}
              reward={reward}
              demoEnabled={data.demo_enabled && import.meta.env.DEV}
              onSimulated={setData}
            />
          )}

          <Panel title="How it works">
            <ol className="tn-steps">
              <li>
                <span className="tn-step-number">1</span>
                <div>
                  <strong>Share your code</strong>
                  <div className="tn-row-sub">Send your code or sign-up link to a friend.</div>
                </div>
              </li>
              <li>
                <span className="tn-step-number">2</span>
                <div>
                  <strong>Your friend signs up</strong>
                  <div className="tn-row-sub">They enter the code when creating a student or teacher account.</div>
                </div>
              </li>
              <li>
                <span className="tn-step-number">3</span>
                <div>
                  <strong>You both earn {reward}</strong>
                  <div className="tn-row-sub">After their first payment, the credit is added for both of you.</div>
                </div>
              </li>
            </ol>
          </Panel>

          <Panel title="Credit history">
            {data.credits.length === 0 ? (
              <EmptyState icon="wallet" title="No credit yet" text="Credit you earn will show up here." />
            ) : (
              <div className="tn-list">
                {data.credits.map((credit) => (
                  <div key={credit.id} className="tn-row">
                    <div className="tn-row-main">
                      <div className="tn-row-title" title={credit.description}>
                        {credit.description}
                      </div>
                      <div className="tn-row-sub">
                        {formatDate(credit.created_at)}
                        {credit.remaining < credit.amount && ` · ${formatTaka(credit.remaining)} left`}
                      </div>
                    </div>
                    <div className="tn-row-end">
                      <strong className="tn-credit-amount">+{formatTaka(credit.amount)}</strong>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Panel>
        </div>
      </div>
    </DashboardLayout>
  );
}

function ShareCard({ code, link, reward }) {
  const [copied, setCopied] = useState("");

  async function copy(text, what) {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(what);
      setTimeout(() => setCopied(""), 2000);
    } catch {
      window.prompt("Copy this:", text);
    }
  }

  return (
    <section className="tn-referral-hero">
      <div className="tn-referral-hero-text">
        <span className="tn-referral-kicker">
          <Icon name="sparkle" size={14} /> Refer a friend
        </span>
        <h2>
          Give {reward}, get {reward}
        </h2>
        <p>When a friend joins with your code and makes their first payment, you both get {reward} off.</p>
      </div>

      <div className="tn-referral-share">
        <span className="tn-referral-label">Your code</span>
        <div className="tn-referral-code-row">
          <span className="tn-referral-code">{code}</span>
          <button type="button" className="tn-button is-primary" onClick={() => copy(code, "code")}>
            <Icon name={copied === "code" ? "check" : "clipboard"} size={16} />
            {copied === "code" ? "Copied" : "Copy code"}
          </button>
        </div>
        <span className="tn-referral-label">Sign-up link</span>
        <div className="tn-inline-form" style={{ margin: 0 }}>
          <input className="tn-input" value={link} readOnly onFocus={(event) => event.target.select()} />
          <button type="button" className="tn-button is-ghost" onClick={() => copy(link, "link")}>
            <Icon name={copied === "link" ? "check" : "link"} size={16} />
            {copied === "link" ? "Copied" : "Copy link"}
          </button>
        </div>
      </div>
    </section>
  );
}

function ReferredByCard({ referredBy, reward, demoEnabled, onSimulated }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function simulate() {
    setError("");
    setBusy(true);
    try {
      onSimulated(await referralService.simulateFirstPayment());
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  if (referredBy.status === "rewarded") {
    return (
      <Panel title="Welcome bonus unlocked">
        <p className="tn-row-sub" style={{ marginTop: 0 }}>
          You joined with {referredBy.name}&apos;s code and made your first payment, so you both received {reward}.
        </p>
      </Panel>
    );
  }

  return (
    <Panel title="Your welcome bonus" subtitle={`You joined with ${referredBy.name}'s code`}>
      <p className="tn-row-sub" style={{ marginTop: 0 }}>
        Make your first payment to unlock {reward} credit for you and {reward} for {referredBy.name}.
      </p>
      {demoEnabled && (
        <div className="tn-demo-box">
          <div className="tn-row-sub" style={{ marginTop: 0 }}>
            Demo only: online payments are not built yet. This acts as if your first payment was confirmed.
          </div>
          {error && <div className="tn-alert is-error">{error}</div>}
          <button type="button" className="tn-button is-ghost" disabled={busy} onClick={simulate}>
            <Icon name="wallet" size={16} />
            {busy ? "Confirming..." : "Simulate first payment"}
          </button>
        </div>
      )}
    </Panel>
  );
}
