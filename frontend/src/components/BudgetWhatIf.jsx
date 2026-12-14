const money = (value) =>
  `$${Number(value || 0).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;

export default function BudgetWhatIf({ quote, lines }) {
  const budget = Number(quote?.budget || 0);
  const total = lines.reduce(
    (sum, line) => sum + Number(line.billing_amount || 0),
    0,
  );
  const difference = total - budget;
  const status =
    budget === 0
      ? "on"
      : Math.abs(difference) < 0.005
        ? "on"
        : difference > 0
          ? "over"
          : "under";
  const scale = Math.max(total, budget) * 1.12 || 1;
  const quoteWidth = Math.min(100, (total / scale) * 100);
  const targetPosition = Math.min(100, (budget / scale) * 100);

  return (
    <section className="panel">
      <div className="phead">
        <h2>Budget</h2>
      </div>
      <div className="pbody">
        <div className="field budget-field">
          <label>Target budget (USD)</label>
          <div className="budget-readonly">
            {quote?.budget == null ? "Not set" : money(budget)}
          </div>
        </div>

        <div className={`variance ${status}`}>
          <span className="v">
            {budget === 0
              ? "—"
              : `${difference > 0 ? "+" : difference < 0 ? "−" : ""}${money(Math.abs(difference))}`}
          </span>
          <span className="t">
            {budget === 0
              ? "set a budget when creating the quote"
              : status === "on"
                ? "exactly on budget"
                : status === "over"
                  ? "over budget"
                  : "under budget"}
          </span>
        </div>

        <div className="gauge">
          <div className="gauge-track">
            <div
              className={`gauge-fill ${status}`}
              style={{ width: `${quoteWidth}%` }}
            />
            {budget > 0 && (
              <div
                className="gauge-target"
                style={{ left: `${targetPosition}%` }}
              />
            )}
          </div>
          <div className="gauge-legend">
            <span>$0</span>
            <span>
              Quote {money(total)} | Target {budget ? money(budget) : "—"}
            </span>
          </div>
        </div>

        <p className="note budget-note">
          Totals come from saved quote lines. Update a position and save it to
          refresh the server-calculated billings.
        </p>
      </div>
    </section>
  );
}
