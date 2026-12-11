import { useEffect, useState } from "react";
import { BarChart3, RefreshCw, AlertCircle, CheckCircle2, FileSpreadsheet } from "lucide-react";
import { getEvaluationSummary } from "../api/client";

function formatPct(value) {
  if (typeof value !== "number" || Number.isNaN(value)) return "n/a";
  const pct = value <= 1 ? value * 100 : value;
  return `${pct.toFixed(2)}%`;
}

function extractMetricEntries(obj, prefix = "") {
  if (!obj || typeof obj !== "object") return [];
  const entries = [];
  for (const [key, val] of Object.entries(obj)) {
    const label = prefix ? `${prefix}.${key}` : key;
    if (typeof val === "number" || typeof val === "boolean" || typeof val === "string") {
      entries.push({ label, val });
    } else if (val && typeof val === "object" && !Array.isArray(val)) {
      entries.push(...extractMetricEntries(val, label));
    }
  }
  return entries;
}

export default function EvaluationPanel() {
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadSummary() {
    setLoading(true);
    setError("");
    try {
      const data = await getEvaluationSummary(30);
      setSummary(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Impossible de charger les métriques");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadSummary();
  }, []);

  const bench30 = summary?.evaluation_30_questions || null;
  const questions = Array.isArray(bench30?.questions) ? bench30.questions : [];
  const extraSets = Object.entries(summary || {}).filter(
    ([key]) => key !== "evaluation_30_questions"
  );

  return (
    <section
      aria-label="Évaluation et métriques"
      className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 shadow-sm"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-subtle)] pb-4">
        <div className="flex items-center gap-2.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-[var(--bg-subtle)] text-[var(--accent-primary)]">
            <BarChart3 className="h-5 w-5" aria-hidden="true" />
          </span>
          <div>
            <h2 className="text-lg font-semibold text-[var(--text-primary)]">
              Évaluation & Métriques de Réponse
            </h2>
            <p className="text-xs text-[var(--text-secondary)]">
              Résultats de evaluation_30_questions.csv et des rapports JSON
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={loadSummary}
          disabled={loading}
          className="inline-flex min-h-[44px] items-center gap-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3.5 py-2 text-sm font-medium text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-subtle)] disabled:cursor-not-allowed disabled:opacity-60"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} aria-hidden="true" />
          <span>{loading ? "Chargement..." : "Actualiser"}</span>
        </button>
      </div>

      {error && (
        <div
          role="alert"
          className="mt-4 flex items-start gap-2.5 rounded-lg border border-amber-300 bg-amber-50 p-3.5 text-sm text-amber-950"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
          <div>
            <p className="font-medium">Métriques indisponibles</p>
            <p className="mt-0.5 text-xs text-amber-900">{error}</p>
          </div>
        </div>
      )}

      {bench30 && (
        <div className="mt-4 space-y-4">
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-subtle)]/60 p-3.5">
              <p className="text-xs font-medium text-[var(--text-secondary)]">Taux exact</p>
              <p className="mt-1 text-2xl font-bold text-[var(--accent-primary)]">
                {typeof bench30.conforme_exact_pct === "number"
                  ? `${bench30.conforme_exact_pct.toFixed(2)}%`
                  : "n/a"}
              </p>
            </div>
            <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-subtle)]/60 p-3.5">
              <p className="text-xs font-medium text-[var(--text-secondary)]">Correspondances exactes</p>
              <p className="mt-1 text-2xl font-bold text-[var(--text-primary)]">
                {bench30.conforme_exact_count ?? 0} / {bench30.total_rows ?? questions.length}
              </p>
            </div>
            <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-subtle)]/60 p-3.5">
              <p className="text-xs font-medium text-[var(--text-secondary)]">Questions chargées</p>
              <p className="mt-1 text-2xl font-bold text-[var(--text-primary)]">
                {questions.length}
              </p>
            </div>
          </div>

          {questions.length > 0 && (
            <div className="overflow-x-auto rounded-lg border border-[var(--border-subtle)]">
              <table className="min-w-full divide-y divide-[var(--border-subtle)] text-left text-xs">
                <thead className="bg-[var(--bg-subtle)] text-[var(--text-primary)]">
                  <tr>
                    <th scope="col" className="px-3 py-2.5 font-semibold">ID</th>
                    <th scope="col" className="px-3 py-2.5 font-semibold">Question</th>
                    <th scope="col" className="px-3 py-2.5 font-semibold">Attendu</th>
                    <th scope="col" className="px-3 py-2.5 font-semibold">Obtenu</th>
                    <th scope="col" className="px-3 py-2.5 font-semibold">Exact</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)] bg-[var(--bg-surface)]">
                  {questions.map((row, index) => {
                    const exactFlag = ["1", "true", "oui", "yes"].includes(
                      String(row.conforme_exact ?? "").trim().toLowerCase()
                    );
                    return (
                      <tr key={`${row.id || "q"}-${index}`} className="hover:bg-[var(--bg-subtle)]/40">
                        <td className="whitespace-nowrap px-3 py-2 font-mono font-medium text-[var(--accent-primary)]">
                          {row.id || index + 1}
                        </td>
                        <td className="max-w-md px-3 py-2 text-[var(--text-primary)]">
                          {row.question || ""}
                        </td>
                        <td className="whitespace-nowrap px-3 py-2 font-mono text-[var(--text-secondary)]">
                          {row.statut_attendu || ""}
                        </td>
                        <td className="whitespace-nowrap px-3 py-2 font-mono text-[var(--text-secondary)]">
                          {row.statut_obtenu || ""}
                        </td>
                        <td className="whitespace-nowrap px-3 py-2">
                          <span
                            className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-medium ${
                              exactFlag
                                ? "border border-emerald-200 bg-emerald-50 text-emerald-900"
                                : "border border-amber-200 bg-amber-50 text-amber-900"
                            }`}
                          >
                            <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                            <span>{exactFlag ? "Oui" : String(row.conforme_exact ?? "Non")}</span>
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {extraSets.length > 0 && (
        <div className="mt-5 grid gap-4 md:grid-cols-2">
          {extraSets.map(([reportName, payload]) => {
            const entries = extractMetricEntries(payload).slice(0, 12);
            return (
              <div
                key={reportName}
                className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-subtle)]/40 p-3.5"
              >
                <div className="flex items-center gap-2 border-b border-[var(--border-subtle)] pb-2">
                  <FileSpreadsheet className="h-4 w-4 text-[var(--accent-secondary)]" aria-hidden="true" />
                  <h3 className="font-mono text-xs font-semibold text-[var(--text-primary)]">
                    {reportName}.json
                  </h3>
                </div>
                <dl className="mt-2.5 space-y-1.5 text-xs">
                  {entries.map(({ label, val }) => (
                    <div key={label} className="flex items-center justify-between gap-2">
                      <dt className="truncate font-mono text-[var(--text-secondary)]">{label}</dt>
                      <dd className="font-mono font-semibold text-[var(--text-primary)]">
                        {typeof val === "number" && val >= 0 && val <= 1 && !label.includes("nb_") && !label.includes("count")
                          ? `${formatPct(val)} (${val})`
                          : String(val)}
                      </dd>
                    </div>
                  ))}
                </dl>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
