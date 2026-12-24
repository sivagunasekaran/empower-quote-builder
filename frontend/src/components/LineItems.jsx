import { useState } from "react";

const money = (value) =>
  value == null
    ? "—"
    : `$${Number(value).toLocaleString("en-US", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      })}`;

const isAdjusted = (value, calculatedValue) =>
  value !== "" &&
  calculatedValue != null &&
  Number.isFinite(Number(value)) &&
  Number(value) !== Number(calculatedValue);

const isPositiveNumber = (value) =>
  value !== "" && Number.isFinite(Number(value)) && Number(value) > 0;

const calculateBillingPreview = (hours, rate) => {
  if (!isPositiveNumber(hours) || !isPositiveNumber(rate)) return null;
  const amount = Number(hours) * Number(rate);
  return Math.round((amount + Number.EPSILON) * 100) / 100;
};

const rowBillingAmount = (row) =>
  row.previewBillingAmount !== undefined
    ? row.previewBillingAmount
    : row.billing_amount;

const threeWeeksAfter = (value) => {
  const [year, month, day] = value.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, day + 21))
    .toISOString()
    .slice(0, 10);
};

const formatResourceDate = (value) => {
  if (!value) return "TBD";
  const [year, month, day] = value.split("-");
  return `${month}/${day}/${year}`;
};

const unstaffedResourceName = (startDate, endDate) =>
  startDate && endDate
    ? `TBD (${formatResourceDate(startDate)} - ${formatResourceDate(endDate)})`
    : "TBD";

function rowFromLine(line, businessSectionId) {
  const calculatedEffortHours =
    line.calculated_effort_hours ?? line.effort_hours;
  const calculatedBillRate = line.calculated_bill_rate ?? line.bill_rate;

  return {
    ...line,
    business_section_id: line.business_section_id || businessSectionId,
    role_id: String(line.role_id || ""),
    tier_id: line.tier_id ? String(line.tier_id) : "",
    geo_location_id: line.geo_location_id
      ? String(line.geo_location_id)
      : "",
    employee_id: line.employee_id ? String(line.employee_id) : "",
    calculated_effort_hours: calculatedEffortHours,
    calculated_bill_rate: calculatedBillRate,
    editEffortHours:
      line.effort_hours == null ? "" : String(line.effort_hours),
    editBillRate: line.bill_rate == null ? "" : String(line.bill_rate),
    dirty: false,
  };
}

export default function LineItems({
  quote,
  lines,
  roles,
  employees,
  tiers,
  geoLocations,
  businessSections,
  selectedBusinessSection,
  defaultBusinessSectionId,
  onAdd,
  onSave,
  onDelete,
  onCalculationPreview,
  busy,
}) {
  const [rows, setRows] = useState([]);
  const editable = quote?.status === "DRAFT";
  const defaultSection = selectedBusinessSection || businessSections[0];
  const [initialRows] = useState(() =>
    lines.map((line) => rowFromLine(line, defaultBusinessSectionId)),
  );
  const displayedRows = rows.length > 0 ? rows : initialRows;

  function updateRow(index, field, value) {
    const updated = { ...displayedRows[index], [field]: value, dirty: true };
    const needsCalculationPreview = [
      "role_id",
      "tier_id",
      "geo_location_id",
      "start_date",
      "end_date",
    ].includes(field);
    updated.calculationPending = needsCalculationPreview;
    updated.previewBillingAmount = needsCalculationPreview
      ? null
      : calculateBillingPreview(updated.editEffortHours, updated.editBillRate);

    setRows((current) => {
      const source = current.length > 0 ? current : initialRows;
      return source.map((row, rowIndex) =>
        rowIndex === index ? updated : row,
      );
    });

    if (needsCalculationPreview) {
      const previewSelection = {
        ...updated,
        effort_hours: isAdjusted(
          updated.editEffortHours,
          updated.calculated_effort_hours,
        )
          ? Number(updated.editEffortHours)
          : null,
        bill_rate: isAdjusted(
          updated.editBillRate,
          updated.calculated_bill_rate,
        )
          ? Number(updated.editBillRate)
          : null,
      };

      onCalculationPreview(previewSelection).then((calculation) => {
        setRows((current) =>
          current.map((row, rowIndex) => {
            if (
              rowIndex !== index ||
              String(row.role_id) !== String(updated.role_id) ||
              String(row.tier_id) !== String(updated.tier_id) ||
              String(row.geo_location_id) !==
                String(updated.geo_location_id) ||
              String(row.business_section_id) !==
                String(updated.business_section_id) ||
              row.start_date !== updated.start_date ||
              row.end_date !== updated.end_date
            ) {
              return row;
            }

            if (!calculation) {
              return {
                ...row,
                calculationPending: false,
                previewBillingAmount: null,
              };
            }

            const hasCustomHours = isAdjusted(
              row.editEffortHours,
              row.calculated_effort_hours,
            );
            const hasCustomRate = isAdjusted(
              row.editBillRate,
              row.calculated_bill_rate,
            );
            const editEffortHours = hasCustomHours
              ? row.editEffortHours
              : String(calculation.effort_hours);
            const editBillRate = hasCustomRate
              ? row.editBillRate
              : String(calculation.bill_rate);

            return {
              ...row,
              calculated_effort_hours:
                calculation.calculated_effort_hours,
              calculated_bill_rate: calculation.calculated_bill_rate,
              editEffortHours,
              editBillRate,
              calculationPending: false,
              previewBillingAmount:
                hasCustomHours || hasCustomRate
                  ? calculateBillingPreview(editEffortHours, editBillRate)
                  : calculation.billing_amount,
            };
          }),
        );
      });
    }
  }

  function addPosition() {
    if (!defaultSection || !roles.length || !geoLocations.length) return;
    const firstTier = tiers.find((tier) => tier.tier_name === "Standard")
      || tiers[0];
    onAdd({
      role_id: roles[0].id,
      business_section_id: defaultSection.id,
      geo_location_id: geoLocations[0].id,
      tier_id: defaultSection.supports_tiers ? firstTier?.id : null,
      employee_id: null,
      start_date: quote.start_date,
      end_date: threeWeeksAfter(quote.start_date),
    });
  }

  const columns = 11;

  return (
    <section className="panel">
      <div className="phead">
        <h2>Line items</h2>
        <span className="spacer"></span>
        <button
          type="button"
          className="btn sm ghost"
          onClick={addPosition}
          disabled={
            !editable ||
            busy ||
            !quote?.start_date ||
            !quote?.end_date ||
            !quote?.rate_card_year ||
            !roles.length ||
            !geoLocations.length ||
            !businessSections.length
          }
        >
          + Add position
        </button>
      </div>

      <div className="pbody tight">
        {!quote ? (
          <p className="note empty-lines">
            Create or open a draft quote before adding positions.
          </p>
        ) : (
          <>
            <div className="tscroll">
              <table className="lines">
                <thead>
                  <tr>
                    <th>ACC ID</th>
                    <th>Role</th>
                    <th>Tier</th>
                    <th>Geo</th>
                    <th>Resource</th>
                    <th>Start date</th>
                    <th>End date</th>
                    <th className="r">Hours</th>
                    <th className="r">Rate</th>
                    <th className="r">Billings</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {displayedRows.length === 0 ? (
                    <tr>
                      <td className="empty-lines" colSpan={columns}>
                        No positions yet. Add a position to calculate its
                        effort and billings from the configured rate card.
                      </td>
                    </tr>
                  ) : (
                    displayedRows.map((row, index) => {
                      const section = businessSections.find(
                        (item) =>
                          item.id === Number(row.business_section_id),
                      );
                      const supportsTiers = section?.supports_tiers !== false;
                      return (
                        <tr key={row.id}>
                          <td className="acc">
                            {row.position_acc_id || `Line ${row.line_number}`}
                            <span className="line-status">{row.status}</span>
                          </td>
                          <td>
                            <select
                              value={row.role_id}
                              disabled={!editable || busy}
                              onChange={(event) =>
                                updateRow(index, "role_id", event.target.value)
                              }
                            >
                              {roles.map((role) => (
                                <option key={role.id} value={role.id}>
                                  {role.role_name}
                                </option>
                              ))}
                            </select>
                          </td>
                          <td>
                            <select
                              value={row.tier_id}
                              disabled={!editable || busy || !supportsTiers}
                              onChange={(event) =>
                                updateRow(index, "tier_id", event.target.value)
                              }
                            >
                              {!supportsTiers && (
                                <option value="">Not applicable</option>
                              )}
                              {supportsTiers &&
                                tiers.map((tier) => (
                                  <option key={tier.id} value={tier.id}>
                                    {tier.tier_name}
                                  </option>
                                ))}
                            </select>
                          </td>
                          <td>
                            <select
                              value={row.geo_location_id}
                              disabled={!editable || busy}
                              onChange={(event) =>
                                updateRow(
                                  index,
                                  "geo_location_id",
                                  event.target.value,
                                )
                              }
                            >
                              {geoLocations.map((location) => (
                                <option key={location.id} value={location.id}>
                                  {location.geo_name}
                                </option>
                              ))}
                            </select>
                          </td>
                          <td>
                            <select
                              className="w-person"
                              value={row.employee_id}
                              disabled={!editable || busy}
                              onChange={(event) =>
                                updateRow(
                                  index,
                                  "employee_id",
                                  event.target.value,
                                )
                              }
                            >
                              <option value="">
                                {unstaffedResourceName(
                                  row.start_date,
                                  row.end_date,
                                )}
                              </option>
                              {employees.map((employee) => (
                                <option key={employee.id} value={employee.id}>
                                  {employee.employee_name}
                                </option>
                              ))}
                            </select>
                          </td>
                          <td>
                            <input
                              type="date"
                              className="w-date"
                              value={row.start_date || ""}
                              max={row.end_date || undefined}
                              disabled={!editable || busy}
                              onChange={(event) =>
                                updateRow(index, "start_date", event.target.value)
                              }
                            />
                          </td>
                          <td>
                            <input
                              type="date"
                              className="w-date"
                              value={row.end_date || ""}
                              min={row.start_date || undefined}
                              disabled={!editable || busy}
                              onChange={(event) =>
                                updateRow(index, "end_date", event.target.value)
                              }
                            />
                          </td>
                          <td className="num-cell r">
                            <div className="editable-number-cell">
                              <input
                                type="number"
                                min="0.01"
                                step="0.01"
                                value={row.editEffortHours}
                                aria-label={`Hours for ${row.position_acc_id || `line ${row.line_number}`}`}
                                disabled={!editable || busy}
                                onChange={(event) =>
                                  updateRow(
                                    index,
                                    "editEffortHours",
                                    event.target.value,
                                  )
                                }
                              />
                              {isAdjusted(
                                row.editEffortHours,
                                row.calculated_effort_hours,
                              ) && (
                                <button
                                  type="button"
                                  className="calc-chip"
                                  title="Click to use the calculated hours"
                                  aria-label={`Reset hours to ${row.calculated_effort_hours}`}
                                  disabled={!editable || busy}
                                  onClick={() =>
                                    updateRow(
                                      index,
                                      "editEffortHours",
                                      String(row.calculated_effort_hours),
                                    )
                                  }
                                >
                                  CALC {row.calculated_effort_hours}
                                </button>
                              )}
                            </div>
                          </td>
                          <td className="num-cell r">
                            <div className="editable-number-cell">
                              <input
                                type="number"
                                min="0.01"
                                step="0.0001"
                                value={row.editBillRate}
                                aria-label={`Rate for ${row.position_acc_id || `line ${row.line_number}`}`}
                                disabled={!editable || busy}
                                onChange={(event) =>
                                  updateRow(
                                    index,
                                    "editBillRate",
                                    event.target.value,
                                  )
                                }
                              />
                              {isAdjusted(
                                row.editBillRate,
                                row.calculated_bill_rate,
                              ) && (
                                <button
                                  type="button"
                                  className="calc-chip"
                                  title="Click to use the calculated rate"
                                  aria-label={`Reset rate to ${row.calculated_bill_rate}`}
                                  disabled={!editable || busy}
                                  onClick={() =>
                                    updateRow(
                                      index,
                                      "editBillRate",
                                      String(row.calculated_bill_rate),
                                    )
                                  }
                                >
                                  CARD{" "}
                                  {Number(row.calculated_bill_rate).toFixed(2)}
                                </button>
                              )}
                            </div>
                          </td>
                          <td className="num-cell r bill">
                            {row.calculationPending
                              ? "Calculating…"
                              : money(rowBillingAmount(row))}
                          </td>
                          <td>
                            <div className="line-actions">
                              <button
                                type="button"
                                className="btn sm"
                                disabled={
                                  !editable ||
                                  busy ||
                                  row.calculationPending ||
                                  !row.dirty ||
                                  !isPositiveNumber(row.editEffortHours) ||
                                  !isPositiveNumber(row.editBillRate)
                                }
                                onClick={() =>
                                  onSave(row.id, {
                                    ...row,
                                    effort_hours: Number(row.editEffortHours),
                                    bill_rate: Number(row.editBillRate),
                                  })
                                }
                              >
                                Save
                              </button>
                              <button
                                type="button"
                                className="rowdel"
                                title="Remove position"
                                aria-label={`Remove ${row.position_acc_id || `line ${row.line_number}`}`}
                                disabled={!editable || busy}
                                onClick={() => {
                                  if (window.confirm("Remove this position?")) {
                                    onDelete(row.id);
                                  }
                                }}
                              >
                                ×
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>

            <div className="totalbar">
              <span className="lbl">Grand total</span>
              <span className="sub">{lines.length} positions</span>
              <span className="val">
                {displayedRows.some((row) => row.calculationPending)
                  ? "Calculating…"
                  : displayedRows.some(
                        (row) =>
                          row.previewBillingAmount === null &&
                          row.dirty,
                      )
                    ? "—"
                    : money(
                        displayedRows.reduce(
                          (total, row) =>
                            total + Number(rowBillingAmount(row) || 0),
                          0,
                        ),
                      )}
              </span>
            </div>
            {displayedRows.some((row) => row.dirty) && (
              <p className="note line-note">
                * Hours, rates, and selection changes update billing live. Save
                to persist your changes.
              </p>
            )}
          </>
        )}
        {quote &&
          editable &&
          (!quote.start_date ||
            !quote.end_date ||
            !quote.rate_card_year) && (
            <p className="note line-note">
              This draft needs start/end dates and a rate-card year before
              positions can be added.
            </p>
          )}
      </div>
    </section>
  );
}
