import { useMemo, useState } from "react";

const money = (value) =>
  `$${Number(value || 0).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;

const escapeHTML = (value) =>
  String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[character]);

function formatDate(value) {
  if (!value) return "TBD";
  return new Date(`${value}T00:00:00`).toLocaleDateString("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  }).replaceAll(" ", "-");
}

function formatUnstaffedResource(startDate, endDate) {
  if (!startDate || !endDate) return "TBD";
  const formatResourceDate = (value) => {
    const [year, month, day] = value.split("-");
    return `${month}/${day}/${year}`;
  };
  return `TBD (${formatResourceDate(startDate)} - ${formatResourceDate(endDate)})`;
}

function buildTable(
  template,
  quote,
  lines,
  roles,
  employees,
  geoLocations,
) {
  const columns = [
    ["position_acc_id", "ACC ID"],
    ["role", "Role"],
    ["geo", "Location"],
    ["resource", "Resource Name"],
    ["start_date", "Start Date"],
    ["end_date", "End Date"],
    ["effort_hours", "Effort (Hrs)"],
    ["bill_rate", "Bill Rate"],
    ["billing_amount", "Billings"],
  ];
  if (template === "internal") {
    columns.splice(4, 0, ["empower_user_id", "Empower User ID"]);
  }

  const roleNames = new Map(roles.map((role) => [role.id, role.role_name]));
  const employeeNames = new Map(
    employees.map((employee) => [employee.id, employee.employee_name]),
  );
  const geoNames = new Map(
    geoLocations.map((location) => [location.id, location.geo_name]),
  );
  const employeeIds = new Map(
    employees.map((employee) => [employee.id, employee.empower_user_id]),
  );
  const rows = lines.map((line) => ({
    ...line,
    role: roleNames.get(line.role_id) || "—",
    geo: geoNames.get(line.geo_location_id) || "—",
    empower_user_id: line.employee_id
      ? employeeIds.get(line.employee_id) || "TBD"
      : "TBD",
    resource: line.employee_id
      ? employeeNames.get(line.employee_id) || line.resource_name || "TBD"
      : formatUnstaffedResource(line.start_date, line.end_date),
  }));
  const total = lines.reduce(
    (sum, line) => sum + Number(line.billing_amount || 0),
    0,
  );
  const headings = columns
    .map(
      ([, label]) =>
        `<th style="background:#14556B;color:white;padding:6px 8px;text-align:left;border:1px solid #D2DAE2">${escapeHTML(label)}</th>`,
    )
    .join("");
  const body = rows
    .map((row, index) => {
      const cells = columns
        .map(([key]) => {
          let value = row[key];
          if (key === "start_date" || key === "end_date") {
            value = formatDate(value);
          } else if (key === "bill_rate" || key === "billing_amount") {
            value = money(value);
          } else if (value == null || value === "") {
            value = "TBD";
          }
          return `<td style="padding:5px 8px;border:1px solid #D2DAE2;${["effort_hours", "bill_rate", "billing_amount"].includes(key) ? "text-align:right;" : ""}">${escapeHTML(value)}</td>`;
        })
        .join("");
      return `<tr style="${index % 2 ? "background:#F3F6F9;" : ""}">${cells}</tr>`;
    })
    .join("");

  return `<table style="border-collapse:collapse;font-family:Calibri,Arial,sans-serif;font-size:11px;width:100%"><caption style="text-align:left;font-weight:bold;padding:6px 0">${escapeHTML(quote?.quote_number || "Quote")} · ${escapeHTML(quote?.customer_name || "")}</caption><thead><tr>${headings}</tr></thead><tbody>${body}</tbody><tfoot><tr><td colspan="${columns.length - 1}" style="background:#14556B;color:white;padding:6px 8px;text-align:right;font-weight:bold">Grand Total</td><td style="background:#14556B;color:white;padding:6px 8px;text-align:right;font-weight:bold">${money(total)}</td></tr></tfoot></table>`;
}

export default function EmailPreview({
  quote,
  lines,
  roles,
  employees,
  geoLocations,
}) {
  const [template, setTemplate] = useState("ail");
  const [message, setMessage] = useState("");

  const html = useMemo(
    () =>
      buildTable(
        template,
        quote,
        lines,
        roles,
        employees,
        geoLocations,
      ),
    [template, quote, lines, roles, employees, geoLocations],
  );
  const total = lines.reduce(
    (sum, line) => sum + Number(line.billing_amount || 0),
    0,
  );

  async function copyTable() {
    try {
      await navigator.clipboard.writeText(html);
      setMessage("Table HTML copied. Paste it into Outlook.");
    } catch (copyError) {
      setMessage(`Could not copy table: ${copyError.message}`);
    }
  }

  return (
    <section className="panel">
      <div className="phead">
        <h2>Email preview</h2>
        <span className="spacer"></span>
        <div className="tabs">
          <button
            type="button"
            aria-pressed={template === "internal"}
            onClick={() => {
              setTemplate("internal");
              setMessage("");
            }}
          >
            Internal
          </button>
          <button
            type="button"
            aria-pressed={template === "ail"}
            onClick={() => {
              setTemplate("ail");
              setMessage("");
            }}
          >
            AIL
          </button>
        </div>
      </div>

      <dl className="mailmeta">
        <div className="mailmeta-row">
          <dt>Quote</dt>
          <dd>{quote?.quote_number || "Create a quote to preview"}</dd>
        </div>
        <div className="mailmeta-row">
          <dt>Customer</dt>
          <dd>{quote?.customer_name || "—"}</dd>
        </div>
        <div className="mailmeta-row">
          <dt>Positions</dt>
          <dd>{lines.length}</dd>
        </div>
        <div className="mailmeta-row">
          <dt>Billings</dt>
          <dd>{money(total)}</dd>
        </div>
      </dl>

      <div className="stage">
        <div
          className="sheet"
          dangerouslySetInnerHTML={{ __html: html }}
        />
      </div>

      <div className="actions">
        <button
          type="button"
          className="btn"
          onClick={copyTable}
          disabled={!quote || lines.length === 0}
        >
          Copy table HTML
        </button>
        <span className="note">
          Preview uses saved quote data only. Nothing is sent from here.
        </span>
      </div>

      {message && (
        <div className="email-message" role="status">
          {message}
        </div>
      )}
    </section>
  );
}
