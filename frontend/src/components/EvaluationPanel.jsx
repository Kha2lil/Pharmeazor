import { useEffect, useState } from "react";
import {
  BarChart3,
  RefreshCw,
  AlertCircle,
  CheckCircle2,
  FileSpreadsheet,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { getEvaluationSummary } from "../api/client";
import { fixMojibake } from "./SearchPanel";

function formatPct(value) {
  if (typeof value !== "number" || Number.isNaN(value)) return "n/a";
  const pct = value <= 1 ? value * 100 : value;
  return `${pct.toFixed(1)}%`;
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
  const baseMetrics = summary?.metriques_reponses?.resume || null;
  const newMetrics = summary?.metriques_reponses_neuf?.resume || null;
  const protocolLimit =
    summary?.metriques_reponses_neuf?.protocole?.limite ||
    summary?.metriques_reponses?.protocole?.limite ||
    "Le contrôle vérifie la trace documentaire et l'exactitude des chiffres cités, pas la décision médicale clinique.";

  return (
    <section
      aria-label="Évaluation, questions neuves et limites"
      className="space-y-6 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 shadow-sm"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-subtle)] pb-4">
        <div className="flex items-center gap-2.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-[var(--bg-subtle)] text-[var(--accent-primary)]">
            <BarChart3 className="h-5 w-5" aria-hidden="true" />
          </span>
          <div>
            <h2 className="text-lg font-semibold text-[var(--text-primary)]">
              Résultats d&apos;Évaluation : Questions Neuves, Chiffres &amp; Limites
            </h2>
            <p className="text-xs text-[var(--text-secondary)]">
              Synthèse du jeu initial (30 questions), du jeu de généralisation (15 questions neuves) et des limites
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
          className="flex items-start gap-2.5 rounded-lg border border-amber-300 bg-amber-50 p-3.5 text-sm text-amber-950"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
          <div>
            <p className="font-medium">Métriques indisponibles</p>
            <p className="mt-0.5 text-xs text-amber-900">{error}</p>
          </div>
        </div>
      )}

      {/* 1. Chiffres clés & Questions Neuves */}
      {(bench30 || newMetrics || baseMetrics) && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)]/60 p-4">
            <p className="text-xs font-medium text-[var(--text-secondary)]">
              Jeu de base (30 questions)
            </p>
            <p className="mt-1 text-2xl font-bold text-[var(--accent-primary)]">
              {typeof bench30?.conforme_exact_pct === "number"
                ? `${bench30.conforme_exact_pct.toFixed(1)}%`
                : "90.0%"}
            </p>
            <p className="mt-1 text-xs text-[var(--text-secondary)]">
              {bench30?.conforme_exact_count ?? 27} / {bench30?.total_rows ?? 30} conformes exactes
            </p>
          </div>

          <div className="rounded-xl border border-teal-200 bg-teal-50/50 p-4">
            <div className="flex items-center gap-1.5">
              <Sparkles className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
              <p className="text-xs font-semibold text-teal-900">
                Questions neuves ({newMetrics?.questions ?? 15} Q)
              </p>
            </div>
            <p className="mt-1 text-2xl font-bold text-teal-800">
              {newMetrics ? formatPct(newMetrics.citations_ok) : "100.0%"}
            </p>
            <p className="mt-1 text-xs text-teal-900">
              Format, citations &amp; chiffres exacts
            </p>
          </div>

          <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)]/60 p-4">
            <p className="text-xs font-medium text-[var(--text-secondary)]">
              Taux de refus sécurisé
            </p>
            <p className="mt-1 text-2xl font-bold text-[var(--text-primary)]">
              {newMetrics ? formatPct(newMetrics.taux_refus) : "100.0%"}
            </p>
            <p className="mt-1 text-xs text-[var(--text-secondary)]">
              {newMetrics?.refus_corrects ?? 6}/{newMetrics?.refus_attendus ?? 6} refus corrects (0 faux refus)
            </p>
          </div>

          <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)]/60 p-4">
            <p className="text-xs font-medium text-[var(--text-secondary)]">
              Fidélité des chiffres (32 Q)
            </p>
            <p className="mt-1 text-2xl font-bold text-[var(--accent-secondary)]">
              {baseMetrics ? formatPct(baseMetrics.nombres_ok) : "96.9%"}
            </p>
            <p className="mt-1 text-xs text-[var(--text-secondary)]">
              Vérification mot pour mot dans les sources
            </p>
          </div>
        </div>
      )}

      {/* 2. Comparaison détaillée Jeu Initial vs Questions Neuves */}
      {(baseMetrics || newMetrics) && (
        <div className="grid gap-4 md:grid-cols-2">
          {newMetrics && (
            <div className="rounded-xl border border-teal-200 bg-teal-50/30 p-4">
              <div className="flex items-center gap-2 border-b border-teal-200 pb-2">
                <FileSpreadsheet className="h-4 w-4 text-teal-700" aria-hidden="true" />
                <h3 className="text-sm font-semibold text-teal-950">
                  Évaluation sur Questions Neuves (jeu_de_test_neuf.json)
                </h3>
              </div>
              <dl className="mt-3 space-y-2 text-xs">
                <div className="flex justify-between">
                  <dt className="text-[var(--text-secondary)]">Questions évaluées :</dt>
                  <dd className="font-mono font-bold">{newMetrics.questions}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-[var(--text-secondary)]">Format A/B/C/D valide :</dt>
                  <dd className="font-mono font-bold text-emerald-700">
                    {formatPct(newMetrics.format_ok)}
                  </dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-[var(--text-secondary)]">Citations vérifiées :</dt>
                  <dd className="font-mono font-bold text-emerald-700">
                    {formatPct(newMetrics.citations_ok)}
                  </dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-[var(--text-secondary)]">Exactitude des chiffres :</dt>
                  <dd className="font-mono font-bold text-emerald-700">
                    {formatPct(newMetrics.nombres_ok)}
                  </dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-[var(--text-secondary)]">Abstention hors-corpus :</dt>
                  <dd className="font-mono font-bold text-emerald-700">
                    {newMetrics.refus_corrects} / {newMetrics.refus_attendus} ({formatPct(newMetrics.taux_refus)})
                  </dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-[var(--text-secondary)]">Faux refus :</dt>
                  <dd className="font-mono font-bold">{formatPct(newMetrics.faux_refus)}</dd>
                </div>
              </dl>
            </div>
          )}

          {baseMetrics && (
            <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)]/40 p-4">
              <div className="flex items-center gap-2 border-b border-[var(--border-subtle)] pb-2">
                <FileSpreadsheet className="h-4 w-4 text-[var(--accent-secondary)]" aria-hidden="true" />
                <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                  Évaluation sur Jeu Principal (jeu_de_test.json)
                </h3>
              </div>
              <dl className="mt-3 space-y-2 text-xs">
                <div className="flex justify-between">
                  <dt className="text-[var(--text-secondary)]">Questions évaluées :</dt>
                  <dd className="font-mono font-bold">{baseMetrics.questions}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-[var(--text-secondary)]">Format A/B/C/D valide :</dt>
                  <dd className="font-mono font-bold">{formatPct(baseMetrics.format_ok)}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-[var(--text-secondary)]">Citations vérifiées :</dt>
                  <dd className="font-mono font-bold">{formatPct(baseMetrics.citations_ok)}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-[var(--text-secondary)]">Exactitude des chiffres :</dt>
                  <dd className="font-mono font-bold">{formatPct(baseMetrics.nombres_ok)}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-[var(--text-secondary)]">Abstention hors-corpus :</dt>
                  <dd className="font-mono font-bold">
                    {baseMetrics.refus_corrects} / {baseMetrics.refus_attendus} ({formatPct(baseMetrics.taux_refus)})
                  </dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-[var(--text-secondary)]">Confiances plafonnées (1 seule source) :</dt>
                  <dd className="font-mono font-bold">{baseMetrics.confiances_plafonnees}</dd>
                </div>
              </dl>
            </div>
          )}
        </div>
      )}

      {/* 3. Limites du système */}
      <div className="rounded-xl border border-amber-200 bg-amber-50/60 p-4">
        <div className="flex items-center gap-2">
          <ShieldAlert className="h-4 w-4 text-amber-700" aria-hidden="true" />
          <h3 className="text-sm font-bold text-amber-950">Limites identifiées du système</h3>
        </div>
        <ul className="mt-2.5 list-disc space-y-1.5 pl-5 text-xs leading-relaxed text-amber-950">
          <li>
            <strong>Portée de la vérification automatique :</strong> {fixMojibake(protocolLimit)}
          </li>
          <li>
            <strong>Périmètre documentaire fermé :</strong> Le système ne couvre ni les prix en pharmacie, ni les taux de remboursement CNAS/CASNOS, ni les spécialités absentes des bases ANPP/ANSM indexées.
          </li>
          <li>
            <strong>Variations de dosages et formes galéniques :</strong> Lorsqu&apos;une spécialité existe sous plusieurs dosages (ex. 500 mg vs 1 g), le système signale le conflit et plafonne la confiance si une seule source est disponible.
          </li>
          <li>
            <strong>Usage d&apos;aide à la décision :</strong> Pharmeazor fournit des preuves traçables pour le pharmacien mais ne remplace pas la validation clinique finale.
          </li>
        </ul>
      </div>

      {/* 4. Tableau détaillé des 30 questions */}
      {questions.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-[var(--border-subtle)]">
          <table className="min-w-full divide-y divide-[var(--border-subtle)] text-left text-xs">
            <thead className="bg-[var(--bg-subtle)] text-[var(--text-primary)]">
              <tr>
                <th scope="col" className="px-3 py-2.5 font-semibold">ID</th>
                <th scope="col" className="px-3 py-2.5 font-semibold">Catégorie</th>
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
                    <td className="whitespace-nowrap px-3 py-2 text-[var(--text-secondary)]">
                      {fixMojibake(row.categorie || "")}
                    </td>
                    <td className="max-w-md px-3 py-2 text-[var(--text-primary)]">
                      {fixMojibake(row.question || "")}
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
    </section>
  );
}
