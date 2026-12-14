import { useEffect, useState } from "react";
import {
  ArrowRight,
  GitBranch,
  Layers,
  RefreshCw,
  AlertCircle,
  Scale,
  CheckCircle2,
  XCircle,
  Sparkles,
} from "lucide-react";
import { getGraphChains } from "../api/client";
import { fixMojibake } from "./SearchPanel";

const COMPARISON_EXAMPLES = [
  {
    id: "comp-1",
    label: "Cas 1 : Interaction entre spécialités algériennes",
    question: "Y a-t-il une interaction entre les spécialités « BIPROTENS » et « AMLIBON » ?",
    sansGraphe: {
      statut: "Échec / Insuffisant (0 extrait)",
      reponse:
        "Aucune donnée trouvée dans les notices ANSM. Les noms commerciaux algériens « BIPROTENS » et « AMLIBON » sont absents du corpus textuel français, ce qui empêche la recherche lexicale de faire le lien.",
    },
    avecGraphe: {
      statut: "Succès (3 sauts dans le graphe)",
      reponse:
        "Oui : niveau « à prendre en compte » entre bisoprolol (BIPROTENS) et amlodipine (AMLIBON). [Sources : graphe.json (E01001), graphe.json (E00879), Thésaurus ANSM]",
    },
    apport:
      "Le graphe établit un pont sémantique entre la nomenclature algérienne (Spécialité → DCI) et le Thésaurus clinique (DCI ↔ DCI), éliminant le silence documentaire.",
  },
  {
    id: "comp-2",
    label: "Cas 2 : Substitution générique active + contrôle d'interaction",
    question:
      "Quels équivalents de « CLOFENAL » existent en Algérie et sont-ils compatibles avec « spironolactone » ?",
    sansGraphe: {
      statut: "Réponse incomplète / Risque réglementaire",
      reponse:
        "Le RAG textuel seul ne distingue pas les spécialités actives en Algérie des spécialités retirées ou non précisées, et ne chaîne pas la substitution avec l'interaction.",
    },
    avecGraphe: {
      statut: "Succès (4 sauts + filtrage réglementaire)",
      reponse:
        "Équivalents actifs : DICLOTHERA, VOLTAFENE (38 spécialités non actives exclues). Statut avec spironolactone : Précaution d'emploi (AINS / Diurétiques).",
    },
    apport:
      "Le graphe filtre automatiquement le statut réglementaire (actif vs retiré) avant de vérifier l'interaction thérapeutique en 4 sauts.",
  },
];

function normalizeChains(payload) {
  if (!payload) return [];
  const raw = Array.isArray(payload)
    ? payload
    : Array.isArray(payload.chains)
      ? payload.chains
      : Array.isArray(payload.chaines)
        ? payload.chaines
        : [];

  return raw.map((chain, index) => {
    const chainId = chain.id || chain.chaine_id || `Chaîne ${index + 1}`;
    const title = fixMojibake(chain.titre || chain.title || chainId);
    const question = fixMojibake(chain.question || "");
    const finalAnswer = fixMojibake(chain.reponse_finale || "");
    const stepsRaw = Array.isArray(chain.steps)
      ? chain.steps
      : Array.isArray(chain.etapes)
        ? chain.etapes.filter((s) => typeof s !== "string" || s.trim().length > 0)
        : [];

    const details = chain.details || {};
    const inferredSteps =
      stepsRaw.length > 0
        ? stepsRaw
        : [
            details.dci_a && {
              etape: 1,
              sujet: "Spécialité A",
              relation: "A_POUR_DCI",
              objet: fixMojibake(details.dci_a),
            },
            details.dci_b && {
              etape: 2,
              sujet: "Spécialité B",
              relation: "A_POUR_DCI",
              objet: fixMojibake(details.dci_b),
            },
            details.niveau && {
              etape: 3,
              sujet: `${fixMojibake(details.dci_a || "DCI 1")} + ${fixMojibake(details.dci_b || "DCI 2")}`,
              relation: "INTERAGIT_AVEC",
              objet: fixMojibake(details.niveau),
            },
            Array.isArray(details.equivalents_actifs) &&
              details.equivalents_actifs.length > 0 && {
                etape: 1,
                sujet: "Spécialité source",
                relation: "EST_EQUIVALENT_ACTIF_DZ",
                objet: details.equivalents_actifs.map(fixMojibake).join(", "),
              },
            details.interaction && {
              etape: 2,
              sujet: "Équivalents actifs",
              relation: "CONTROLE_INTERACTION",
              objet: fixMojibake(details.interaction),
            },
            details.dci_patient && {
              etape: 1,
              sujet: "Spécialité patient",
              relation: "A_POUR_DCI",
              objet: fixMojibake(details.dci_patient),
            },
            Array.isArray(details.alertes) &&
              details.alertes.length > 0 && {
                etape: 2,
                sujet: fixMojibake(details.dci_patient || "DCI"),
                relation: "INTERAGIT_AVEC_CLASSE",
                objet: `${details.alertes.length} interaction(s) détectée(s)`,
              },
            Array.isArray(details.ecartees) &&
              details.ecartees.length > 0 && {
                etape: 2,
                sujet: "Classe ATC M01A",
                relation: "FILTRE_INTERACTION",
                objet: `${details.ecartees.length} molécule(s) écartée(s)`,
              },
          ].filter(Boolean);

    const steps = inferredSteps.map((step, sIdx) => ({
      stepNumber: step.etape ?? step.step ?? sIdx + 1,
      subject: fixMojibake(step.sujet || step.subject || `Étape ${sIdx + 1}`),
      relation: fixMojibake(step.relation || step.predicat || "LIEN_GRAPHE"),
      object: fixMojibake(step.objet || step.object || ""),
      detail: fixMojibake(step.description || step.detail || ""),
    }));

    return {
      chainId,
      title,
      question,
      finalAnswer,
      status: chain.succes ? "Succès" : chain.status || "",
      steps,
      details,
    };
  });
}

export default function GraphChainViewer() {
  const [chains, setChains] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [selectedCompId, setSelectedCompId] = useState(COMPARISON_EXAMPLES[0].id);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadChains() {
    setLoading(true);
    setError("");
    try {
      const data = await getGraphChains();
      const parsed = normalizeChains(data);
      setChains(parsed);
      if (parsed.length > 0) {
        setSelectedId((prev) =>
          parsed.some((item) => item.chainId === prev) ? prev : parsed[0].chainId
        );
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Impossible de charger les chaînes");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadChains();
  }, []);

  const activeChain = chains.find((c) => c.chainId === selectedId) || chains[0] || null;
  const activeComp =
    COMPARISON_EXAMPLES.find((c) => c.id === selectedCompId) || COMPARISON_EXAMPLES[0];

  return (
    <div className="space-y-6">
      {/* Section 1 : Comparaison Sans Graphe vs Avec Graphe */}
      <section
        aria-label="Comparaison sans graphe et avec graphe"
        className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 shadow-sm"
      >
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-subtle)] pb-4">
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-teal-50 text-[var(--accent-primary)]">
              <Scale className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <h2 className="text-lg font-semibold text-[var(--text-primary)]">
                Comparaison : Sans Graphe vs Avec Graphe
              </h2>
              <p className="text-xs text-[var(--text-secondary)]">
                Mise en évidence de l&apos;apport structurel du graphe pharmaceutique sur un cas concret
              </p>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            {COMPARISON_EXAMPLES.map((ex) => (
              <button
                key={ex.id}
                type="button"
                onClick={() => setSelectedCompId(ex.id)}
                className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                  selectedCompId === ex.id
                    ? "border-[var(--accent-primary)] bg-[var(--accent-primary)] text-white"
                    : "border-[var(--border-subtle)] bg-[var(--bg-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                {ex.label}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-4 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-subtle)]/50 p-3">
          <span className="text-xs font-semibold uppercase tracking-wide text-[var(--text-secondary)]">
            Question testée :
          </span>
          <p className="mt-0.5 text-sm font-semibold text-[var(--text-primary)]">
            {activeComp.question}
          </p>
        </div>

        <div className="mt-4 grid gap-4 md:grid-cols-2">
          {/* Sans Graphe */}
          <div className="rounded-xl border border-red-200 bg-red-50/40 p-4">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <XCircle className="h-4 w-4 text-red-600" aria-hidden="true" />
                <h3 className="text-sm font-bold text-red-950">Sans graphe (RAG textuel seul)</h3>
              </div>
              <span className="rounded-full border border-red-200 bg-white px-2.5 py-0.5 text-[11px] font-semibold text-red-800">
                {activeComp.sansGraphe.statut}
              </span>
            </div>
            <p className="mt-3 text-sm leading-relaxed text-red-950/90">
              {activeComp.sansGraphe.reponse}
            </p>
          </div>

          {/* Avec Graphe */}
          <div className="rounded-xl border border-emerald-200 bg-emerald-50/40 p-4">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-700" aria-hidden="true" />
                <h3 className="text-sm font-bold text-emerald-950">
                  Avec graphe (Pharmeazor Hybride)
                </h3>
              </div>
              <span className="rounded-full border border-emerald-200 bg-white px-2.5 py-0.5 text-[11px] font-semibold text-emerald-900">
                {activeComp.avecGraphe.statut}
              </span>
            </div>
            <p className="mt-3 text-sm leading-relaxed text-emerald-950">
              {activeComp.avecGraphe.reponse}
            </p>
          </div>
        </div>

        <div className="mt-4 flex items-start gap-2.5 rounded-lg border border-teal-200 bg-teal-50/60 p-3.5 text-xs text-teal-950">
          <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-teal-700" aria-hidden="true" />
          <div>
            <span className="font-bold">Ce que le graphe change : </span>
            <span>{activeComp.apport}</span>
          </div>
        </div>
      </section>

      {/* Section 2 : Chaînes de raisonnement multi-étapes */}
      <section
        aria-label="Chaînes de raisonnement multi-étapes"
        className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 shadow-sm"
      >
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-subtle)] pb-4">
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-[var(--bg-subtle)] text-[var(--accent-primary)]">
              <GitBranch className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <h2 className="text-lg font-semibold text-[var(--text-primary)]">
                Chaînes de Raisonnement Multi-Étapes
              </h2>
              <p className="text-xs text-[var(--text-secondary)]">
                Parcours réel sujet → relation → objet dans le graphe Pharmeazor
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={loadChains}
            disabled={loading}
            className="inline-flex min-h-[44px] items-center gap-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3.5 py-2 text-sm font-medium text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-subtle)] disabled:cursor-not-allowed disabled:opacity-60"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} aria-hidden="true" />
            <span>{loading ? "Chargement..." : "Recharger"}</span>
          </button>
        </div>

        {error && (
          <div
            role="alert"
            className="mt-4 flex items-start gap-2.5 rounded-lg border border-amber-300 bg-amber-50 p-3.5 text-sm text-amber-950"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
            <div>
              <p className="font-medium">Chaînes indisponibles</p>
              <p className="mt-0.5 text-xs text-amber-900">{error}</p>
            </div>
          </div>
        )}

        {chains.length > 0 && (
          <div className="mt-4 grid gap-4 lg:grid-cols-12">
            <div className="space-y-2 lg:col-span-4" role="tablist" aria-label="Chaînes de graphe">
              {chains.map((chain) => {
                const isSelected = activeChain && activeChain.chainId === chain.chainId;
                return (
                  <button
                    key={chain.chainId}
                    type="button"
                    role="tab"
                    aria-selected={isSelected}
                    onClick={() => setSelectedId(chain.chainId)}
                    className={`flex min-h-[44px] w-full flex-col items-start rounded-lg border p-3 text-left transition-colors ${
                      isSelected
                        ? "border-[var(--accent-primary)] bg-teal-50/70 text-[var(--text-primary)]"
                        : "border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]"
                    }`}
                  >
                    <div className="flex w-full items-center justify-between gap-2">
                      <span className="font-mono text-xs font-semibold text-[var(--accent-primary)]">
                        {chain.chainId}
                      </span>
                      {chain.status && (
                        <span className="rounded bg-emerald-100 px-2 py-0.5 text-[11px] font-medium text-emerald-900">
                          {chain.status}
                        </span>
                      )}
                    </div>
                    <span className="mt-1 line-clamp-2 text-sm font-medium text-[var(--text-primary)]">
                      {chain.title}
                    </span>
                  </button>
                );
              })}
            </div>

            <div className="lg:col-span-8">
              {activeChain && (
                <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)]/60 p-4 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-subtle)] pb-3">
                    <div>
                      <h3 className="text-base font-semibold text-[var(--text-primary)]">
                        {activeChain.title}
                      </h3>
                      {activeChain.question && (
                        <p className="mt-1 text-xs font-medium text-[var(--text-secondary)]">
                          Question : {activeChain.question}
                        </p>
                      )}
                    </div>
                    <span className="inline-flex items-center gap-1.5 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2.5 py-1 text-xs font-medium text-[var(--text-secondary)]">
                      <Layers className="h-3.5 w-3.5 text-[var(--accent-secondary)]" aria-hidden="true" />
                      {activeChain.steps.length} sauts
                    </span>
                  </div>

                  {activeChain.steps.length > 0 && (
                    <ol className="space-y-2.5">
                      {activeChain.steps.map((step, idx) => (
                        <li
                          key={`${activeChain.chainId}-hop-${idx}`}
                          className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-3"
                        >
                          <div className="flex flex-wrap items-center gap-2 text-xs">
                            <span className="rounded bg-[var(--accent-primary)] px-2 py-0.5 font-semibold text-white">
                              Saut {step.stepNumber}
                            </span>
                            <span className="rounded border border-sky-200 bg-sky-50 px-2 py-0.5 font-mono font-medium text-sky-900">
                              {step.relation}
                            </span>
                          </div>

                          <div className="mt-2 flex flex-wrap items-center gap-2 text-sm font-medium text-[var(--text-primary)]">
                            <span className="rounded-md bg-[var(--bg-subtle)] px-2.5 py-1">
                              {step.subject}
                            </span>
                            {step.object && (
                              <>
                                <ArrowRight
                                  className="h-4 w-4 shrink-0 text-[var(--accent-primary)]"
                                  aria-hidden="true"
                                />
                                <span className="rounded-md border border-teal-200 bg-teal-50 px-2.5 py-1 text-teal-950">
                                  {step.object}
                                </span>
                              </>
                            )}
                          </div>
                        </li>
                      ))}
                    </ol>
                  )}

                  {activeChain.finalAnswer && (
                    <div className="rounded-lg border border-teal-200 bg-white p-3.5">
                      <p className="text-xs font-bold uppercase tracking-wide text-teal-800">
                        Réponse finale validée par le graphe :
                      </p>
                      <p className="mt-1 text-sm leading-relaxed text-[var(--text-primary)]">
                        {activeChain.finalAnswer}
                      </p>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        )}
      </section>
    </div>
  );
}