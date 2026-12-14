import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import Header from "./components/Header";
import QuoteSetup from "./components/QuoteSetup";
import LineItems from "./components/LineItems";
import EmailPreview from "./components/EmailPreview";
import BudgetWhatIf from "./components/BudgetWhatIf";
import MarginInternal from "./components/MarginInternal";
import Validation from "./components/Validation";

const BUSINESS_SECTION_ID = Number(
  import.meta.env.VITE_DEFAULT_BUSINESS_SECTION_ID || 1,
);

function linePayload(line, businessSectionId) {
  return {
    role_id: Number(line.role_id),
    business_section_id: Number(line.business_section_id || businessSectionId),
    geo_location_id: Number(line.geo_location_id),
    tier_id: line.tier_id ? Number(line.tier_id) : null,
    employee_id: line.employee_id ? Number(line.employee_id) : null,
    start_date: line.start_date || null,
    end_date: line.end_date || null,
    ...(line.effort_hours !== undefined
      ? { effort_hours: line.effort_hours }
      : {}),
    ...(line.bill_rate !== undefined ? { bill_rate: line.bill_rate } : {}),
  };
}

function lineUpdatePayload(line, businessSectionId) {
  return {
    ...linePayload(line, businessSectionId),
    effort_hours: Number(line.editEffortHours ?? line.effort_hours),
    bill_rate: Number(line.editBillRate ?? line.bill_rate),
  };
}

export default function App() {
  const [catalog, setCatalog] = useState({
    quotes: [],
    roles: [],
    employees: [],
    tiers: [],
    geoLocations: [],
    businessSections: [],
  });
  const [activeQuote, setActiveQuote] = useState(null);
  const [lines, setLines] = useState([]);
  const [lineRevision, setLineRevision] = useState(0);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [connected, setConnected] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [setupKey, setSetupKey] = useState(0);

  const refreshLines = useCallback(async (quoteNumber) => {
    const result = await api.listQuoteLines(quoteNumber);
    setLines(result);
    return result;
  }, []);

  const refreshQuotes = useCallback(async () => {
    const quotes = await api.listQuotes();
    setCatalog((current) => ({ ...current, quotes }));
    return quotes;
  }, []);

  useEffect(() => {
    let mounted = true;

    Promise.all([
      api.listQuotes(),
      api.listRoles(),
      api.listEmployees(),
      api.listTiers(),
      api.listGeoLocations(),
      api.listBusinessSections(),
    ])
      .then(
        ([
          quotes,
          roles,
          employees,
          tiers,
          geoLocations,
          businessSections,
        ]) => {
          if (!mounted) return;
          setCatalog({
            quotes,
            roles,
            employees: employees.filter(
              (employee) => employee.status === "ACTIVE",
            ),
            tiers: tiers.filter((tier) => tier.status === "ACTIVE"),
            geoLocations: geoLocations.filter(
              (location) => location.status === "ACTIVE",
            ),
            businessSections,
          });
          setConnected(true);
        },
      )
      .catch((loadError) => {
        if (mounted) setError(`Could not load quote data: ${loadError.message}`);
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });

    return () => {
      mounted = false;
    };
  }, []);

  async function createQuote(payload) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const quote = await api.createQuote(payload);
      setActiveQuote(quote);
      setLines([]);
      setLineRevision((revision) => revision + 1);
      await refreshQuotes();
      setNotice(`Draft ${quote.quote_number} created.`);
      return quote;
    } catch (createError) {
      setError(createError.message);
      return null;
    } finally {
      setBusy(false);
    }
  }

  async function openQuote(quoteNumber) {
    if (!quoteNumber) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const [quote, quoteLines] = await Promise.all([
        api.getQuote(quoteNumber),
        api.listQuoteLines(quoteNumber),
      ]);
      setActiveQuote(quote);
      setLines(quoteLines);
      setLineRevision((revision) => revision + 1);
      setNotice(`Loaded ${quote.quote_number}.`);
    } catch (openError) {
      setError(openError.message);
    } finally {
      setBusy(false);
    }
  }

  async function addLine(values) {
    if (!activeQuote) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const nextLineNumber =
        Math.max(0, ...lines.map((line) => line.line_number)) + 1;
      const created = await api.createQuoteLine(
        activeQuote.quote_number,
        {
          ...linePayload(values, BUSINESS_SECTION_ID),
          line_number: nextLineNumber,
        },
      );
      setLines((current) => [...current, created]);
      setLineRevision((revision) => revision + 1);
      setNotice(`Position ${created.position_acc_id || created.id} added.`);
    } catch (createError) {
      setError(createError.message);
    } finally {
      setBusy(false);
    }
  }

  async function saveLine(lineId, values) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const updated = await api.updateQuoteLine(
        lineId,
        lineUpdatePayload(values, BUSINESS_SECTION_ID),
      );
      setLines((current) =>
        current.map((line) => (line.id === lineId ? updated : line)),
      );
      setLineRevision((revision) => revision + 1);
      setNotice("Position updated.");
    } catch (saveError) {
      setError(saveError.message);
    } finally {
      setBusy(false);
    }
  }

  async function deleteLine(lineId) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await api.deleteQuoteLine(lineId);
      setLines((current) => current.filter((line) => line.id !== lineId));
      setLineRevision((revision) => revision + 1);
      setNotice("Position removed.");
    } catch (deleteError) {
      setError(deleteError.message);
    } finally {
      setBusy(false);
    }
  }

  async function previewCalculation(selection) {
    setError("");
    try {
      return await api.previewQuoteLine(
        activeQuote.quote_number,
        linePayload(selection, BUSINESS_SECTION_ID),
      );
    } catch (previewError) {
      setError(`Calculation preview failed: ${previewError.message}`);
      return null;
    }
  }

  async function finalizeQuote() {
    if (!activeQuote || activeQuote.status !== "DRAFT") return;
    const confirmed = window.confirm(
      "Finalize this quote? This validates it and changes its status to SENT.",
    );
    if (!confirmed) return;

    setBusy(true);
    setError("");
    setNotice("");
    try {
      const quote = await api.submitQuote(activeQuote.quote_number);
      setActiveQuote(quote);
      await refreshLines(quote.quote_number);
      setLineRevision((revision) => revision + 1);
      await refreshQuotes();
      setNotice(`Quote ${quote.quote_number} finalized.`);
    } catch (submitError) {
      setError(submitError.message);
    } finally {
      setBusy(false);
    }
  }

  function startNewQuote() {
    setActiveQuote(null);
    setLines([]);
    setError("");
    setNotice("");
    setSetupKey((key) => key + 1);
  }

  const businessSections = catalog.businessSections;
  const selectedBusinessSection =
    businessSections.find(
      (section) => section.id === BUSINESS_SECTION_ID,
    ) || businessSections[0];

  return (
    <>
      <Header connected={connected} loading={loading} />

      <div className="shell">
        <main>
          {(error || notice) && (
            <div
              className={`app-message ${error ? "error" : "success"}`}
              role={error ? "alert" : "status"}
            >
              <span>{error || notice}</span>
              <button
                type="button"
                aria-label="Dismiss message"
                onClick={() => {
                  setError("");
                  setNotice("");
                }}
              >
                ×
              </button>
            </div>
          )}

          <QuoteSetup
            key={setupKey}
            quote={activeQuote}
            quotes={catalog.quotes}
            onCreate={createQuote}
            onOpen={openQuote}
            onNew={startNewQuote}
            onFinalize={finalizeQuote}
            busy={busy}
            loading={loading}
          />

          <LineItems
            key={`${activeQuote?.quote_number || "no-quote"}-${lineRevision}`}
            quote={activeQuote}
            lines={lines}
            roles={catalog.roles}
            employees={catalog.employees}
            tiers={catalog.tiers}
            geoLocations={catalog.geoLocations}
            businessSections={businessSections}
            selectedBusinessSection={selectedBusinessSection}
            defaultBusinessSectionId={
              selectedBusinessSection?.id || BUSINESS_SECTION_ID
            }
            onAdd={addLine}
            onSave={saveLine}
            onDelete={deleteLine}
            onCalculationPreview={previewCalculation}
            busy={busy || loading}
          />

          <EmailPreview
            quote={activeQuote}
            lines={lines}
            roles={catalog.roles}
            employees={catalog.employees}
            geoLocations={catalog.geoLocations}
          />
        </main>

        <aside>
          <BudgetWhatIf quote={activeQuote} lines={lines} />
          <MarginInternal quote={activeQuote} lines={lines} />
          <Validation quote={activeQuote} lines={lines} />
        </aside>
      </div>
    </>
  );
}
