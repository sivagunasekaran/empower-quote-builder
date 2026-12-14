import { useState } from "react";

function runValidation(quote, lines) {
  const issues = [];
  let checks = 2;

  if (!quote) {
    issues.push({
      severity: "ERROR",
      message: "No quote is open",
      detail: "Create or open a draft quote before validating.",
    });
  } else {
    if (!quote.start_date || !quote.end_date) {
      issues.push({
        severity: "ERROR",
        message: "Quote dates are incomplete",
        detail: "Set a start and end date on the quote.",
      });
    } else if (quote.end_date < quote.start_date) {
      issues.push({
        severity: "ERROR",
        message: "Quote end date is before its start date",
        detail: `${quote.start_date} to ${quote.end_date}`,
      });
    }
  }

  if (quote && lines.length === 0) {
    issues.push({
      severity: "ERROR",
      message: "Quote has no positions",
      detail: "Add at least one line item.",
    });
  }

  lines.forEach((line) => {
    checks += 5;
    const name = line.position_acc_id || `Line ${line.line_number}`;
    if (!line.role_id || !line.geo_location_id) {
      issues.push({
        severity: "ERROR",
        message: `${name}: role or geography is missing`,
        detail: "Choose an active role and geography.",
      });
    }
    if (Number(line.effort_hours) <= 0) {
      issues.push({
        severity: "ERROR",
        message: `${name}: effort is missing or zero`,
        detail: "Save the line with valid start and end dates.",
      });
    }
    if (line.bill_rate == null || line.billing_amount == null) {
      issues.push({
        severity: "ERROR",
        message: `${name}: rate or billings are missing`,
        detail: "Check the selected rate-card year and classification.",
      });
    } else if (
      Math.abs(
        Number(line.billing_amount) -
          Number(line.effort_hours) * Number(line.bill_rate),
      ) > 0.01
    ) {
      issues.push({
        severity: "ERROR",
        message: `${name}: billings do not reconcile`,
        detail: "Server-calculated billings differ from effort × bill rate.",
      });
    }
    if (
      line.start_date &&
      line.end_date &&
      line.start_date > line.end_date
    ) {
      issues.push({
        severity: "ERROR",
        message: `${name}: start date is after end date`,
        detail: `${line.start_date} to ${line.end_date}`,
      });
    }
    if (!line.employee_id) {
      issues.push({
        severity: "WARNING",
        message: `${name}: unstaffed`,
        detail: "An employee can be assigned before finalizing.",
      });
    }
  });

  const errors = issues.filter((issue) => issue.severity === "ERROR").length;
  const warnings = issues.filter(
    (issue) => issue.severity === "WARNING",
  ).length;

  return {
    issues,
    checks,
    errors,
    warnings,
    status: errors ? "fail" : warnings ? "warn" : "pass",
  };
}

export default function Validation({ quote, lines }) {
  const result = runValidation(quote, lines);
  const [lastRun, setLastRun] = useState("Initial check");

  function rerun() {
    setLastRun("Validation re-run");
  }

  const statusLabel =
    result.status === "pass"
      ? "Pass"
      : result.status === "warn"
        ? `Warn · ${result.warnings}`
        : `Fail · ${result.errors}`;

  return (
    <section className="panel">
      <div className="phead">
        <h2>Validation</h2>
        <span className="spacer"></span>
        <button
          type="button"
          className="btn sm"
          onClick={rerun}
        >
          Re-run
        </button>
      </div>
      <div className="pbody">
        <div className={`vstatus ${result.status}`}>
          <span className="dot"></span>
          <span className="st">{statusLabel}</span>
          <span className="ct">{result.checks} checks</span>
        </div>
        {result.issues.length === 0 ? (
          <p className="note">
            Saved quote data is consistent. Finalize to run the backend
            submission validation as well.
          </p>
        ) : (
          <div className="issues">
            {result.issues.map((issue, index) => (
              <div className="issue" key={`${issue.message}-${index}`}>
                <span className={`sev ${issue.severity}`}>
                  {issue.severity}
                </span>
                <span className="msg">{issue.message}</span>
                <span className="det">{issue.detail}</span>
              </div>
            ))}
          </div>
        )}
        <div className="validation-footer">
          <span className="note">{lastRun}</span>
        </div>
      </div>
    </section>
  );
}
