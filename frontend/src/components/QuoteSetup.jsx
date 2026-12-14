import { useState } from "react";

const today = new Date();
const defaultYear = today.getFullYear();
const defaultStart = [
  defaultYear,
  String(today.getMonth() + 1).padStart(2, "0"),
  String(today.getDate()).padStart(2, "0"),
].join("-");
const defaultEnd = `${defaultYear}-12-31`;

export default function QuoteSetup({
  quote,
  quotes,
  onCreate,
  onOpen,
  onNew,
  onFinalize,
  busy,
  loading,
}) {
  const [quoteNumber, setQuoteNumber] = useState(`ART-${defaultYear}-001`);
  const [customerName, setCustomerName] = useState("Empower Retirement");
  const [deliveryLead, setDeliveryLead] = useState("");
  const [startDate, setStartDate] = useState(defaultStart);
  const [endDate, setEndDate] = useState(defaultEnd);
  const [rateYear, setRateYear] = useState("2025");
  const [budget, setBudget] = useState("");
  const [existingQuote, setExistingQuote] = useState("");

  async function submit(event) {
    event.preventDefault();
    await onCreate({
      quote_number: quoteNumber.trim(),
      customer_name: customerName.trim() || null,
      delivery_lead: deliveryLead.trim() || null,
      start_date: startDate || null,
      end_date: endDate || null,
      year: startDate ? Number(startDate.slice(0, 4)) : defaultYear,
      rate_card_year: Number(rateYear),
      budget: budget ? Number(budget) : 0,
    });
  }

  return (
    <section className="panel">
      <div className="phead">
        <h2>Quote setup</h2>
        <span className="spacer"></span>
        {quote && <span className="chip">{quote.status}</span>}
        {quote && (
          <button
            type="button"
            className="btn sm ghost"
            onClick={onNew}
            disabled={busy || loading}
          >
            HOME
          </button>
        )}
      </div>

      <div className="pbody">
        {quote ? (
          <>
            <div className="setup-grid quote-summary">
              <div className="field">
                <label>ART / Quote number</label>
                <div>{quote.quote_number}</div>
              </div>
              <div className="field">
                <label>Customer</label>
                <div>{quote.customer_name || "—"}</div>
              </div>
              <div className="field">
                <label>Delivery Lead</label>
                <div>{quote.delivery_lead || "—"}</div>
              </div>
              <div className="field">
                <label>Quote period</label>
                <div>
                  {quote.start_date || "—"} to {quote.end_date || "—"}
                </div>
              </div>
              <div className="field">
                <label>Rate card year</label>
                <div>{quote.rate_card_year || "—"}</div>
              </div>
              <div className="field">
                <label>Budget</label>
                <div>
                  {quote.budget == null
                    ? "Not set"
                    : `$${Number(quote.budget).toLocaleString("en-US")}`}
                </div>
              </div>
            </div>

            {quote.status === "DRAFT" && (
              <div className="setup-actions">
                <button
                  type="button"
                  className="btn primary"
                  onClick={onFinalize}
                  disabled={busy || loading}
                >
                  Finalize quote
                </button>
                <span className="note">
                  Finalizing validates the quote, issues position IDs, and
                  locks further edits.
                </span>
              </div>
            )}
          </>
        ) : (
          <form onSubmit={submit}>
            <div className="setup-grid">
              <div className="field">
                <label htmlFor="quote-number">ART / Quote number</label>
                <input
                  id="quote-number"
                  required
                  maxLength={50}
                  value={quoteNumber}
                  onChange={(event) => setQuoteNumber(event.target.value)}
                />
              </div>
              <div className="field">
                <label htmlFor="customer-name">Customer</label>
                <input
                  id="customer-name"
                  value={customerName}
                  onChange={(event) => setCustomerName(event.target.value)}
                />
              </div>
              <div className="field">
                <label htmlFor="delivery-lead">Delivery Lead</label>
                <input
                  id="delivery-lead"
                  value={deliveryLead}
                  onChange={(event) => setDeliveryLead(event.target.value)}
                />
              </div>
              <div className="field">
                <label htmlFor="quote-start">Default start</label>
                <input
                  id="quote-start"
                  type="date"
                  required
                  max={endDate || undefined}
                  value={startDate}
                  onChange={(event) => setStartDate(event.target.value)}
                />
              </div>
              <div className="field">
                <label htmlFor="quote-end">Default end</label>
                <input
                  id="quote-end"
                  type="date"
                  required
                  min={startDate || undefined}
                  value={endDate}
                  onChange={(event) => setEndDate(event.target.value)}
                />
              </div>
              <div className="field">
                <label htmlFor="rate-year">Rate card year</label>
                <input
                  id="rate-year"
                  type="number"
                  min="2000"
                  max="2100"
                  required
                  value={rateYear}
                  onChange={(event) => setRateYear(event.target.value)}
                />
              </div>
              <div className="field">
                <label htmlFor="quote-budget">Target budget (USD)</label>
                <input
                  id="quote-budget"
                  type="number"
                  min="0"
                  step="0.01"
                  value={budget}
                  onChange={(event) => setBudget(event.target.value)}
                />
              </div>
            </div>
            <div className="setup-actions">
              <button
                type="submit"
                className="btn primary"
                disabled={busy || loading}
              >
                {busy ? "Creating…" : loading ? "Loading…" : "Create draft"}
              </button>
              {quotes.length > 0 && (
                <>
                  <label htmlFor="existing-quote">Open saved quote</label>
                  <select
                    id="existing-quote"
                    value={existingQuote}
                    onChange={(event) => setExistingQuote(event.target.value)}
                  >
                    <option value="">Select a quote</option>
                    {quotes.map((savedQuote) => (
                      <option
                        key={savedQuote.quote_number}
                        value={savedQuote.quote_number}
                      >
                        {savedQuote.quote_number} · {savedQuote.status}
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    className="btn"
                    disabled={busy || loading || !existingQuote}
                    onClick={() => onOpen(existingQuote)}
                  >
                    Open
                  </button>
                </>
              )}
            </div>
          </form>
        )}
      </div>
    </section>
  );
}
