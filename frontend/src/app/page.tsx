import Link from "next/link";

const shortcuts = [
  {
    number: "01",
    title: "Score an applicant",
    description: "Estimate default risk and review the factors behind the score.",
    href: "/score",
    action: "Open scoring",
  },
  {
    number: "02",
    title: "Compare modes",
    description: "Compare standard and thin-file model results for one applicant.",
    href: "/score/compare",
    action: "Compare models",
  },
  {
    number: "03",
    title: "Upload a batch",
    description: "Score a CSV file and review its processing status.",
    href: "/batch",
    action: "Open batch scoring",
  },
];

export default function Home() {
  return (
    <div className="dashboard">
      <section className="welcome-panel" aria-labelledby="welcome-title">
        <p className="eyebrow">HOME CREDIT DEFAULT-RISK RESEARCH</p>
        <h1 id="welcome-title">Make risk easier to understand.</h1>
        <p className="welcome-copy">
          Explore calibrated risk estimates with clear explanations. CreditLens
          is a research demonstrator, not a lending decision system.
        </p>
        <Link className="button button-primary" href="/score">
          Score an applicant
          <span aria-hidden="true">→</span>
        </Link>
      </section>

      <section className="section-block" aria-labelledby="shortcuts-title">
        <div className="section-heading">
          <div>
            <p className="eyebrow">GET STARTED</p>
            <h2 id="shortcuts-title">Choose a workflow</h2>
          </div>
          <p>Use sample or synthetic data only.</p>
        </div>
        <div className="shortcut-grid">
          {shortcuts.map((shortcut) => (
            <Link
              className="shortcut-card"
              href={shortcut.href}
              key={shortcut.href}
            >
              <span className="shortcut-number">{shortcut.number}</span>
              <h3>{shortcut.title}</h3>
              <p>{shortcut.description}</p>
              <span className="text-link">
                {shortcut.action}
                <span aria-hidden="true"> →</span>
              </span>
            </Link>
          ))}
        </div>
      </section>

      <section className="activity-panel" aria-labelledby="activity-title">
        <div className="section-heading">
          <div>
            <p className="eyebrow">YOUR WORKSPACE</p>
            <h2 id="activity-title">Recent predictions</h2>
          </div>
          <Link className="text-link" href="/history">
            View history <span aria-hidden="true">→</span>
          </Link>
        </div>
        <div className="empty-state">
          <span className="empty-state-mark" aria-hidden="true">
            —
          </span>
          <div>
            <h3>No predictions yet</h3>
            <p>Score a synthetic applicant to start building your history.</p>
          </div>
        </div>
      </section>
    </div>
  );
}
