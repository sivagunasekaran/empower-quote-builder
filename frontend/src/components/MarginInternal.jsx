const money = (value) =>
  `$${Number(value || 0).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;

export default function MarginInternal({ quote, lines }) {
  const billings = lines.reduce(
    (sum, line) => sum + Number(line.billing_amount || 0),
    0,
  );

  return (
    <section className="panel">
      <div className="phead">
        <h2>Margin · internal</h2>
      </div>
      <div className="pbody">
        <div className="locked">
          <b>Confidential fields are not available</b>
          The current API returns quote-line billings but does not expose
          payroll cost or contract revenue. Those values are not estimated or
          included in the email preview.
        </div>
        <div className="kv">
          <span className="k">Saved billings</span>
          <span className="v">{money(billings)}</span>
        </div>
        <div className="kv">
          <span className="k">Payroll cost</span>
          <span className="v">Not provided by API</span>
        </div>
        <div className="kv">
          <span className="k">Contract revenue</span>
          <span className="v">
            {quote?.revenue == null ? "Not provided by API" : money(quote.revenue)}
          </span>
        </div>
        <div className="kv">
          <span className="k">CCI</span>
          <span className="v">Not calculated</span>
        </div>
      </div>
    </section>
  );
}
