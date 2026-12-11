import { useEffect, useState } from "react";
import { ArrowRight, GitBranch, Layers, RefreshCw, AlertCircle } from "lucide-react";
import { getGraphChains } from "../api/client";

function normalizeChains(payload) {
  if (!payload) return [];
  const raw = Array.isArray(payload)
    ? payload
    : Array.isArray(payload.chains)
      ? payload.chains
      : Array.isArray(payload.chaines)
        ? payload.chaines
        : typeof payload === "object"
          ? Object.entries(payload)
              .filter(([key]) => key !== "source")
              .map(([id, value], idx) =>
                typeof value === "object" && value !== null
                  ? { id: value.id || id || `chain-${idx + 1}`, ...value }
                  : { id: `chain-${idx + 1}`, label: String(value) }
              )
          : [];

  return raw.map((chain, index) => {
    const chainId = chain.id || chain.chaine_id || chain.name || `chain-${index + 1}`;
    const title = chain.title || chain.titre || chain.question || chain.label || chainId;
    const stepsRaw =
      chain.steps || chain.etapes || chain.hops || chain.nodes || chain.edges || chain.path || [];
    const steps = Array.isArray(stepsRaw)
      ? stepsRaw.map((step, sIdx) => {
          if (typeof step === "string") {
            return {
              stepNumber: sIdx + 1,
              subject: step,
              relation: "step",
              object: "",
              detail: "",
            };
          }
          return {
            stepNumber: step.etape ?? step.step ?? sIdx + 1,
            subject:
              step.sujet ||
              step.subject ||
              step.from ||
              step.source ||
              step.node ||
              step.entite ||
              `Hop ${sIdx + 1}`,
            relation:
              step.relation ||
              step.predicat ||
              step.predicate ||
              step.edge ||
              step.type ||
              "link",
            object:
              step.objet ||
              step.object ||
              step.to ||
              step.target ||
              step.valeur ||
              step.value ||
              "",
            detail: step.description || step.detail || step.note || step.preuve || "",
          };
        })
      : [];

    return {
      chainId,
      title,
      status: chain.status || chain.statut || chain.result || "",
      steps,
      raw: chain,
    };
  });
}

export default function GraphChainViewer() {
  const [chains, setChains] = useState([]);
  const [selectedId, setSelectedId] = useState("");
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

  return (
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
              Sauts sujet → relation → objet issus de chaines_multi_etapes.json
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

      {!error && !loading && chains.length === 0 && (
        <p className="mt-4 text-sm text-[var(--text-secondary)]">
          Aucune chaîne de graphe trouvée.
        </p>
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
                      <span className="rounded bg-[var(--bg-subtle)] px-2 py-0.5 text-[11px] font-medium text-[var(--text-primary)]">
                        {String(chain.status)}
                      </span>
                    )}
                  </div>
                  <span className="mt-1 line-clamp-2 text-sm font-medium text-[var(--text-primary)]">
                    {String(chain.title)}
                  </span>
                  <span className="mt-1 text-xs text-[var(--text-secondary)]">
                    {chain.steps.length} {chain.steps.length === 1 ? "étape" : "étapes"}
                  </span>
                </button>
              );
            })}
          </div>

          <div className="lg:col-span-8">
            {activeChain && (
              <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)]/60 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-subtle)] pb-3">
                  <div>
                    <p className="font-mono text-xs text-[var(--accent-primary)]">
                      {activeChain.chainId}
                    </p>
                    <h3 className="text-base font-semibold text-[var(--text-primary)]">
                      {String(activeChain.title)}
                    </h3>
                  </div>
                  <span className="inline-flex items-center gap-1.5 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2.5 py-1 text-xs font-medium text-[var(--text-secondary)]">
                    <Layers className="h-3.5 w-3.5 text-[var(--accent-secondary)]" aria-hidden="true" />
                    {activeChain.steps.length} sauts
                  </span>
                </div>

                {activeChain.steps.length > 0 ? (
                  <ol className="mt-4 space-y-3">
                    {activeChain.steps.map((step, idx) => (
                      <li
                        key={`${activeChain.chainId}-hop-${idx}`}
                        className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-3.5"
                      >
                        <div className="flex flex-wrap items-center gap-2 text-xs">
                          <span className="rounded bg-[var(--accent-primary)] px-2 py-0.5 font-semibold text-white">
                            Étape {step.stepNumber}
                          </span>
                          <span className="rounded border border-sky-200 bg-sky-50 px-2 py-0.5 font-mono font-medium text-sky-900">
                            {String(step.relation)}
                          </span>
                        </div>

                        <div className="mt-2.5 flex flex-wrap items-center gap-2 text-sm font-medium text-[var(--text-primary)]">
                          <span className="rounded-md bg-[var(--bg-subtle)] px-2.5 py-1">
                            {String(step.subject)}
                          </span>
                          {step.object && (
                            <>
                              <ArrowRight
                                className="h-4 w-4 shrink-0 text-[var(--accent-primary)]"
                                aria-hidden="true"
                              />
                              <span className="rounded-md border border-teal-200 bg-teal-50 px-2.5 py-1 text-teal-950">
                                {String(step.object)}
                              </span>
                            </>
                          )}
                        </div>

                        {step.detail && (
                          <p className="mt-2 text-xs leading-relaxed text-[var(--text-secondary)]">
                            {String(step.detail)}
                          </p>
                        )}
                      </li>
                    ))}
                  </ol>
                ) : (
                  <pre className="mt-3 overflow-x-auto rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-3 text-xs text-[var(--text-primary)]">
                    {JSON.stringify(activeChain.raw, null, 2)}
                  </pre>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
