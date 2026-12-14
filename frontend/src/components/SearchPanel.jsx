import { useState } from "react";
import {
  Search,
  AlertCircle,
  BookOpen,
  ShieldCheck,
  FileText,
  ExternalLink,
  X,
  Copy,
  Check,
  Pill,
  AlertTriangle,
} from "lucide-react";
import { runSearch } from "../api/client";

const SAMPLE_QUESTIONS = [
  "Quelle est la posologie maximale de DETENSIEL ?",
  "Peut-on associer bisoprolol et amlodipine ?",
  "Quels sont les équivalents enregistrés en Algérie pour DOLIPRANE ?",
  "Quelle est la posologie de moliprane ?",
];

export function cleanDisplayText(raw) {
  if (typeof raw !== "string" || !raw) return raw || "";

  let text = raw;
  try {
    if (/[ÃÂâ]/.test(text)) {
      const bytes = Uint8Array.from(text, (ch) => ch.charCodeAt(0) & 0xff);
      text = new TextDecoder("utf-8", { fatal: false }).decode(bytes);
    }
  } catch {
    // Keep original text if byte decoding fails
  }

  return text
    .replace(/\u202f/g, " ")
    .replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/g, " ")
    .replace(/\uFFFD/g, "")
    .replace(/\s{2,}/g, " ")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

export function fixMojibake(str) {
  return cleanDisplayText(str);
}

function extractConfidenceOnly(data) {
  const warnings = Array.isArray(data?.avertissements)
    ? data.avertissements.map(cleanDisplayText).filter(Boolean)
    : [];

  const rawText = cleanDisplayText(data?.reponse_regles || data?.answer || "");
  const dMatch = rawText.match(
    /\(d\)\s*Niveau de confiance et limites\s*:?\s*([\s\S]*?)(?=\n\s*\([a-c]\)\s|$)/i
  );

  const lines = [];
  if (dMatch && dMatch[1]) {
    dMatch[1]
      .split("\n")
      .map((line) => cleanDisplayText(line))
      .filter(
        (line) =>
          line &&
          !/^\([a-c]\)/i.test(line) &&
          !/^R[eé]ponse du syst[eè]me/i.test(line)
      )
      .forEach((line) => lines.push(line));
  }

  return { lines, warnings };
}

export function ConfidenceOnlySectionD({ data }) {
  const { lines, warnings } = extractConfidenceOnly(data);

  return (
    <div className="mt-2.5 space-y-2">
      {lines.length > 0 && (
        <div className="space-y-1.5 text-sm text-[var(--text-primary)]">
          {lines.map((line, idx) => (
            <p key={idx} className="leading-relaxed">
              {line}
            </p>
          ))}
        </div>
      )}

      {warnings.length > 0 && (
        <ul className="list-disc space-y-1 pl-5 text-xs text-amber-900">
          {warnings.map((w, idx) => (
            <li key={idx}>{w}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function RequirementOneResultView({ data }) {
  if (!data) return null;

  const answerText = fixMojibake(data.reponse_regles || data.answer || "");
  const rawSources = Array.isArray(data.sources) ? data.sources : [];
  const resultItems = Array.isArray(data.results) ? data.results : [];

  if (!answerText && rawSources.length === 0 && resultItems.length === 0) {
    return null;
  }

  return (
    <section className="space-y-4 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4 shadow-sm">
      {answerText && (
        <div>
          <h3 className="text-base font-semibold text-[var(--text-primary)]">
            Réponse du système
          </h3>
          <pre className="mt-2 whitespace-pre-wrap rounded-lg bg-[var(--bg-subtle)]/60 p-3 font-sans text-sm leading-relaxed text-[var(--text-primary)]">
            {answerText}
          </pre>
        </div>
      )}

      <div>
        <h3 className="text-sm font-semibold text-[var(--text-primary)]">
          Sources citées ({rawSources.length || resultItems.length})
        </h3>
        {rawSources.length > 0 && (
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-[var(--text-secondary)]">
            {rawSources.map((src, i) => (
              <li key={i}>
                {fixMojibake(typeof src === "string" ? src : JSON.stringify(src))}
              </li>
            ))}
          </ul>
        )}

        {resultItems.length > 0 && (
          <div className="mt-3 space-y-2">
            {resultItems.map((item, idx) => (
              <div
                key={item.chunk_id || `${item.doc_id}-${idx}`}
                className="rounded-lg border border-[var(--border-subtle)] p-3 text-xs text-[var(--text-secondary)]"
              >
                <div className="font-semibold text-[var(--text-primary)]">
                  {fixMojibake(
                    item.titre || item.rubrique || item.doc_id || `Source #${idx + 1}`
                  )}
                </div>
                <div className="mt-1 flex flex-wrap gap-3">
                  {item.source && <span>Source: {fixMojibake(item.source)}</span>}
                  {item.doc_id && <span>doc_id: {item.doc_id}</span>}
                  {item.chunk_id && <span>chunk_id: {item.chunk_id}</span>}
                </div>
                {item.url && (
                  <a
                    href={item.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="mt-1 inline-block font-medium text-[var(--accent-secondary)] underline"
                  >
                    {item.url}
                  </a>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}

function getItemId(item, idx) {
  return item?.chunk_id || item?.doc_id || item?.id || `extrait-${idx + 1}`;
}

function getBaseDocId(item) {
  const raw = String(item?.doc_id || item?.chunk_id || item?.id || "").trim();
  return raw.split(":")[0];
}

function getFullestText(item) {
  const candidates = [
    item?.full_text,
    item?.content,
    item?.texte,
    item?.text,
    item?.chunk_text,
    item?.passage,
    item?.contenu,
  ]
    .filter((v) => typeof v === "string" && v.trim().length > 0)
    .map((v) => v.trim());

  if (candidates.length === 0) return "";
  return candidates.reduce((longest, current) =>
    current.length > longest.length ? current : longest
  );
}

function formatScore(val) {
  return typeof val === "number" ? val.toFixed(4) : val ?? "n/a";
}

function stripSectionHeader(text) {
  if (!text) return "";
  return text
    .replace(
      /^(?:\*{0,2}\([a-d]\)\s*(?:Réponse\s+courte|Explication\s+(?:détaillée|simple)|Sources(?:\s+citées)?|Niveau\s+de\s+confiance(?:\s+et\s+limites)?)\*{0,2}\s*[:\-–]?\s*)+/i,
      ""
    )
    .replace(
      /^(?:Réponse\s+courte|Explication\s+(?:détaillée|simple)|Sources(?:\s+citées)?|Niveau\s+de\s+confiance(?:\s+et\s+limites)?)\s*[:\-–]\s*/i,
      ""
    )
    .trim();
}

function parseValidatedSections(text) {
  if (!text || typeof text !== "string") return null;
  const trimmed = text.trim();
  if (!trimmed) return null;

  const regexA = /(?:^|\n)\s*\(a\)\s*Réponse\s+courte\s*[:\-–]?/i;
  const regexB = /(?:^|\n)\s*\(b\)\s*Explication\s+détaillée\s*[:\-–]?/i;
  const regexC = /(?:^|\n)\s*\(c\)\s*Sources\s*[:\-–]?/i;
  const regexD = /(?:^|\n)\s*\(d\)\s*Niveau\s+de\s+confiance\s+et\s+limites\s*[:\-–]?/i;

  const mA = trimmed.match(regexA);
  const mB = trimmed.match(regexB);
  const mC = trimmed.match(regexC);
  const mD = trimmed.match(regexD);

  if (mA && mB) {
    const startA = mA.index + mA[0].length;
    const endA = mB.index;

    const startB = mB.index + mB[0].length;
    const endB = mC ? mC.index : mD ? mD.index : trimmed.length;

    const startC = mC ? mC.index + mC[0].length : -1;
    const endC = mC ? (mD ? mD.index : trimmed.length) : -1;

    const startD = mD ? mD.index + mD[0].length : -1;

    let rawA = trimmed.slice(startA, endA).trim();
    let rawB = trimmed.slice(startB, endB).trim();
    const rawC = startC !== -1 ? trimmed.slice(startC, endC).trim() : "";
    const rawD = startD !== -1 ? trimmed.slice(startD).trim() : "";

    const innerAMatch = rawB.match(
      /\*{0,2}\(a\)\s*Réponse\s+courte\*{0,2}\s*[:\-–]?\s*([\s\S]*?)(?=\n\s*\*{0,2}\(b\)|$)/i
    );
    const innerBMatch = rawB.match(
      /\*{0,2}\(b\)\s*Explication\s+simple\*{0,2}\s*[:\-–]?\s*([\s\S]*?)(?=\n\s*\*{0,2}\(c\)|$)/i
    );

    if (innerAMatch && (!rawA || /^\*{0,2}\(a\)/i.test(rawA))) {
      rawA = innerAMatch[1].trim();
    }
    if (innerBMatch) {
      rawB = innerBMatch[1].trim();
    }

    return {
      a: stripSectionHeader(rawA),
      b: stripSectionHeader(rawB),
      c: stripSectionHeader(rawC),
      d: stripSectionHeader(rawD),
      raw: trimmed,
    };
  }

  return {
    a: stripSectionHeader(trimmed),
    b: "",
    c: "",
    d: "",
    raw: trimmed,
  };
}

function isMissingTargetDrugAnswer(questionText, answerText, responseData) {
  const combined = `${cleanDisplayText(answerText || "")} ${cleanDisplayText(
    responseData?.message_securite || ""
  )}`.toLowerCase();

  if (!combined.trim()) return false;

  const noDataSignals = [
    "aucune donnée",
    "aucune donnee",
    "ne mentionne pas",
    "ne fait référence à",
    "ne fait reference a",
    "n'est pas mentionné",
    "n'est pas mentionne",
    "pas disponible",
    "non trouvé",
    "non trouve",
    "aucune information",
    "aucune donnée d'interaction",
    "aucune donnee d'interaction",
  ];

  const hasNoDataSignal = noDataSignals.some((sig) => combined.includes(sig));
  if (!hasNoDataSignal) return false;

  const qTokens = (questionText || "")
    .replace(/[?.,!:;()"'«»]/g, " ")
    .split(/\s+/)
    .filter(
      (w) =>
        w.length >= 4 &&
        !/^(quelle|quel|quels|quelles|est|de|des|du|la|le|les|avec|pour|dans|sur|et|ou|y|a|ai|as|ont|sont|posologie|maximale|interaction|interactions|effets|indesirables|indésirables|contre|associer)$/i.test(
          w
        )
    );

  if (qTokens.length === 0) return true;

  return qTokens.some((tok) => combined.includes(tok.toLowerCase()));
}

function buildShortAnswer(results) {
  if (!results.length) return { summary: "", refs: [] };
  const top = results[0];
  const topText = getFullestText(top);
  const firstSentence = topText.split(/(?<=[.!?])\s+/)[0] || topText;
  const summary =
    firstSentence.length > 240
      ? `${firstSentence.slice(0, 240).trimEnd()}...`
      : firstSentence || "Extrait pertinent identifié dans la base documentaire.";
  const refs = results.slice(0, 2).map((item, idx) => ({
    id: getItemId(item, idx),
    item,
    idx,
  }));
  return { summary, refs };
}

function computeConfidence(results, hasValidatedAnswer, responseData) {
  const rawText = cleanDisplayText(responseData?.reponse_regles || responseData?.answer || "");
  const inlineMatch = rawText.match(
    /Niveau de confiance(?:\s+et limites)?\s*:\s*([^\n.]+)/i
  );
  const backendLevel =
    responseData?.niveau_confiance ||
    responseData?.confiance ||
    responseData?.confidence ||
    (inlineMatch ? inlineMatch[1].trim() : "");

  if (backendLevel) {
    const lower = String(backendLevel).toLowerCase();
    const badgeClass =
      lower.includes("élev") || lower.includes("eleve") || lower.includes("haut")
        ? "border-emerald-200 bg-emerald-50 text-emerald-900"
        : lower.includes("moyen")
          ? "border-sky-200 bg-sky-50 text-sky-900"
          : "border-amber-200 bg-amber-50 text-amber-900";
    return {
      level: cleanDisplayText(String(backendLevel)),
      badgeClass,
      note: "Niveau de confiance fourni par le système.",
    };
  }

  if (!results.length && hasValidatedAnswer) {
    return {
      level: "Vérifiée (Règles)",
      badgeClass: "border-emerald-200 bg-emerald-50 text-emerald-900",
      note: "Réponse issue directement des référentiels réglementaires (nomenclature / interactions).",
    };
  }
  if (!results.length) {
    return {
      level: "Faible",
      badgeClass: "border-amber-200 bg-amber-50 text-amber-900",
      note: "Aucun extrait pertinent n'a été retourné pour cette requête.",
    };
  }
  const topScore = typeof results[0]?.score === "number" ? results[0].score : 0;
  if (results.length >= 3 && topScore >= 0.5) {
    return {
      level: "Élevée",
      badgeClass: "border-emerald-200 bg-emerald-50 text-emerald-900",
      note: "Plusieurs extraits concordants avec un score de pertinence élevé.",
    };
  }
  if (results.length >= 2 || topScore > 0) {
    return {
      level: "Moyenne",
      badgeClass: "border-sky-200 bg-sky-50 text-sky-900",
      note: "Extraits pertinents disponibles ; vérifiez la source officielle avant décision clinique.",
    };
  }
  return {
    level: "Faible",
    badgeClass: "border-amber-200 bg-amber-50 text-amber-900",
    note: "Correspondance limitée ; reformulez la question ou vérifiez le périmètre.",
  };
}

function computeAutoK(queryText) {
  const lower = queryText.toLowerCase();
  const multiSignals = [
    "associer",
    "association",
    "interaction",
    "équivalent",
    "equivalent",
    "comparer",
    " et ",
    " avec ",
  ];
  const hasMultiSignal = multiSignals.some((token) => lower.includes(token));
  const wordCount = lower.split(/\s+/).filter(Boolean).length;
  if (hasMultiSignal && wordCount >= 10) return 10;
  if (hasMultiSignal || wordCount >= 12) return 8;
  return 5;
}

export default function SearchPanel() {
  const [question, setQuestion] = useState(SAMPLE_QUESTIONS[0]);
  const [results, setResults] = useState([]);
  const [responseData, setResponseData] = useState(null);
  const [meta, setMeta] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [safetyNotice, setSafetyNotice] = useState(null);
  const [validatedAnswer, setValidatedAnswer] = useState("");
  const [citedSources, setCitedSources] = useState([]);
  const [warnings, setWarnings] = useState([]);
  const [activeSource, setActiveSource] = useState(null);
  const [copiedId, setCopiedId] = useState("");

  async function executeSearch(queryText) {
    const trimmed = queryText.trim();
    if (!trimmed) {
      setError("Veuillez saisir une question pharmaceutique avant de lancer la recherche.");
      return;
    }

    setLoading(true);
    setError("");
    setActiveSource(null);
    setSafetyNotice(null);
    setValidatedAnswer("");
    setCitedSources([]);
    setWarnings([]);

    try {
      const autoK = computeAutoK(trimmed);
      const payload = await runSearch({
        question: trimmed,
        mode: "hybrid",
        profil: "sel",
        k: autoK,
      });

      if (payload.statut && payload.statut !== "ok") {
        setResults([]);
        setMeta(null);
        setSafetyNotice({
          statut: payload.statut,
          message:
            payload.message_securite ||
            "Requête bloquée par les règles de sécurité pharmaceutique.",
        });
        return;
      }

      const nextResults = Array.isArray(payload.results) ? payload.results : [];
      setResponseData(payload);
      setResults(nextResults);
      setValidatedAnswer(payload.reponse_regles || "");
      setCitedSources(Array.isArray(payload.sources) ? payload.sources : []);
      setWarnings(Array.isArray(payload.avertissements) ? payload.avertissements : []);
      setMeta({
        mode: payload.mode,
        profil: payload.profil,
        k: payload.k,
        count: payload.count ?? nextResults.length,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Échec de la requête de recherche");
    } finally {
      setLoading(false);
    }
  }

  function handleSubmit(e) {
    e.preventDefault();
    executeSearch(question);
  }

  function openSourceReader(item, idx) {
    const id = getItemId(item, idx);
    const fullText = getFullestText(item);
    setActiveSource({
      id,
      rank: item?.rank ?? idx + 1,
      source: item?.source || "non précisée",
      autorite: item?.autorite || "",
      medicament: item?.medicament || "",
      titre: item?.titre || "",
      rubrique: item?.rubrique || "",
      url: item?.url || "",
      date_collecte: item?.date_collecte || "",
      score: formatScore(item?.score),
      fullText,
    });
  }

  function openCitationById(rawToken) {
    const cleanId = rawToken.replace(/^\[|\]$/g, "").trim();
    const baseCleanId = cleanId.split(":")[0];

    const matchIdx = results.findIndex((item, idx) => {
      const itemFullId = getItemId(item, idx);
      const itemBaseId = getBaseDocId(item);
      return (
        itemFullId === cleanId ||
        itemBaseId === baseCleanId ||
        itemFullId.startsWith(baseCleanId)
      );
    });

    if (matchIdx !== -1) {
      openSourceReader(results[matchIdx], matchIdx);
    } else {
      setActiveSource({
        id: cleanId,
        rank: 1,
        source: "Référentiel cité",
        autorite: "",
        medicament: "",
        titre: `Source citée [${cleanId}]`,
        rubrique: "",
        url: "",
        date_collecte: "",
        score: "n/a",
        fullText: `Référence documentaire [${cleanId}] citée dans la réponse vérifiée. Consultez la liste des extraits en section C pour accéder au document complet.`,
      });
    }
  }

  function renderTextWithCitations(text, keyPrefix = "cit") {
    if (!text) return null;
    const parts = text.split(/(\[\s*[a-f0-9]{8,16}(?::[a-z0-9_:-]+)?\s*\])/gi);

    return parts.map((part, idx) => {
      if (/^\[\s*[a-f0-9]{8,16}(?::[a-z0-9_:-]+)?\s*\]$/i.test(part)) {
        const normalized = `[${part.replace(/^\[|\]$/g, "").trim()}]`;
        return (
          <button
            key={`${keyPrefix}-${idx}`}
            type="button"
            onClick={() => openCitationById(normalized)}
            title={`Ouvrir la source ${normalized}`}
            className="mx-0.5 inline-flex items-center rounded bg-teal-100 px-1.5 py-0.5 font-mono text-xs font-semibold text-teal-900 underline decoration-teal-600/60 transition-colors hover:bg-teal-200 hover:text-teal-950"
          >
            {normalized}
          </button>
        );
      }
      return <span key={`${keyPrefix}-${idx}`}>{part}</span>;
    });
  }

  async function handleCopyText(id, text) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      setTimeout(() => {
        setCopiedId((prev) => (prev === id ? "" : prev));
      }, 1800);
    } catch {
      // Clipboard API unavailable
    }
  }

  const parsedSections = parseValidatedSections(validatedAnswer);
  const shortAnswer = buildShortAnswer(results);
  const confidence = computeConfidence(results, Boolean(validatedAnswer), responseData);
  const hasDisplayableContent = results.length > 0 || Boolean(validatedAnswer);
  const stopAfterA = isMissingTargetDrugAnswer(question, validatedAnswer, responseData);

  return (
    <section
      aria-label="Recherche pharmaceutique et preuves cliniques"
      className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 shadow-sm"
    >
      <div className="flex items-center gap-2.5 border-b border-[var(--border-subtle)] pb-4">
        <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-[var(--bg-subtle)] text-[var(--accent-secondary)]">
          <Search className="h-5 w-5" aria-hidden="true" />
        </span>
        <div>
          <h2 className="text-lg font-semibold text-[var(--text-primary)]">
            Recherche pharmaceutique &amp; preuves cliniques
          </h2>
          <p className="text-xs text-[var(--text-secondary)]">
            Réponse structurée A / B / C / D / E avec accès direct aux sources ANPP et BDPM
          </p>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="mt-4 space-y-4">
        <div>
          <label
            htmlFor="search-question"
            className="block text-sm font-medium text-[var(--text-primary)]"
          >
            Question pharmaceutique
          </label>
          <input
            id="search-question"
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Saisissez une seule question à la fois..."
            className="mt-1.5 min-h-[44px] w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3.5 py-2 text-sm text-[var(--text-primary)] focus:border-[var(--accent-primary)] focus:outline-none"
          />
          <p className="mt-1 text-xs text-[var(--text-secondary)]">
            Saisissez une seule question à la fois.
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            {SAMPLE_QUESTIONS.map((sample) => (
              <button
                key={sample}
                type="button"
                onClick={() => setQuestion(sample)}
                className="min-h-[36px] rounded-full border border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-3 py-1 text-xs text-[var(--text-secondary)] transition-colors hover:border-[var(--accent-primary)] hover:text-[var(--text-primary)]"
              >
                {sample}
              </button>
            ))}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <button
            type="submit"
            disabled={loading}
            className="inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-[var(--accent-primary)] px-5 py-2.5 text-sm font-semibold text-white transition-opacity hover:opacity-95 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <Search className="h-4 w-4" aria-hidden="true" />
            <span>{loading ? "Recherche en cours..." : "Lancer la recherche"}</span>
          </button>

          {meta && (
            <p className="text-xs text-[var(--text-secondary)]">
              <strong className="text-[var(--text-primary)]">{meta.count}</strong> extraits analysés
            </p>
          )}
        </div>
      </form>

      {error && (
        <div
          role="alert"
          className="mt-4 flex items-start gap-2.5 rounded-lg border border-red-300 bg-red-50 p-3.5 text-sm text-red-950"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-700" aria-hidden="true" />
          <div>
            <p className="font-medium">Erreur lors de la recherche</p>
            <p className="mt-0.5 text-xs text-red-900">{error}</p>
          </div>
        </div>
      )}

      {safetyNotice && (
        <div
          role="status"
          className="mt-4 flex items-start gap-2.5 rounded-lg border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950"
        >
          <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" aria-hidden="true" />
          <div>
            <p className="font-semibold">
              Abstention de sécurité ({safetyNotice.statut})
            </p>
            <p className="mt-1 whitespace-pre-line text-sm text-amber-900">
              {safetyNotice.message}
            </p>
          </div>
        </div>
      )}

      {warnings.length > 0 && !stopAfterA && (
        <div
          role="note"
          className="mt-4 flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50/70 p-3.5 text-xs text-amber-950"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
          <div className="space-y-1">
            <p className="font-semibold">Précautions et avertissements réglementaires</p>
            <ul className="list-disc space-y-0.5 pl-4 text-amber-900">
              {warnings.map((w, idx) => (
                <li key={`warn-${idx}`}>{w}</li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {hasDisplayableContent && (
        <div className="mt-6 space-y-4">
          {/* A — Réponse simple */}
          <div className="rounded-xl border border-[var(--border-subtle)] border-l-4 border-l-teal-600 bg-teal-50/40 p-4 shadow-sm">
            <div className="flex items-center gap-2">
              <span className="rounded-md bg-teal-700 px-2 py-0.5 font-mono text-xs font-bold text-white">
                A
              </span>
              <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                Réponse simple
              </h3>
            </div>
            {parsedSections?.a ? (
              <div className="mt-2.5 whitespace-pre-line text-sm leading-relaxed text-[var(--text-primary)]">
                {renderTextWithCitations(parsedSections.a, "sec-a")}
              </div>
            ) : (
              <p className="mt-2.5 text-sm leading-relaxed text-[var(--text-primary)]">
                {shortAnswer.summary}{" "}
                {!stopAfterA &&
                  shortAnswer.refs.map((ref) => (
                    <button
                      key={`ref-a-${ref.id}-${ref.idx}`}
                      type="button"
                      onClick={() => openSourceReader(ref.item, ref.idx)}
                      className="ml-1 inline-flex items-center rounded bg-teal-100 px-1.5 py-0.5 font-mono text-xs font-semibold text-teal-900 underline decoration-teal-600/60 hover:bg-teal-200"
                    >
                      [{ref.id}]
                    </button>
                  ))}
              </p>
            )}
          </div>

          {/* B — Réponse détaillée */}
          {!stopAfterA && (
            <div className="rounded-xl border border-[var(--border-subtle)] border-l-4 border-l-sky-600 bg-sky-50/40 p-4 shadow-sm">
              <div className="flex items-center gap-2">
                <span className="rounded-md bg-sky-700 px-2 py-0.5 font-mono text-xs font-bold text-white">
                  B
                </span>
                <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                  Réponse détaillée
                </h3>
              </div>

              {parsedSections?.b && (
                <div className="mt-2.5 whitespace-pre-line rounded-lg border border-sky-200 bg-[var(--bg-surface)] p-3 text-sm leading-relaxed text-[var(--text-primary)]">
                  {renderTextWithCitations(parsedSections.b, "sec-b")}
                </div>
              )}

              {results.length > 0 && (
                <ul className="mt-3 space-y-2.5">
                  {results.map((item, idx) => {
                    const id = getItemId(item, idx);
                    const fullText = getFullestText(item);
                    return (
                      <li
                        key={`detail-${id}-${idx}`}
                        className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-3"
                      >
                        <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-2">
                            <button
                              type="button"
                              onClick={() => openSourceReader(item, idx)}
                              className="font-mono text-xs font-semibold text-[var(--accent-secondary)] underline hover:opacity-80"
                            >
                              [{id}]
                            </button>
                            {item.medicament && (
                              <span className="inline-flex items-center gap-1 rounded bg-[var(--bg-subtle)] px-2 py-0.5 text-xs font-medium text-[var(--text-primary)]">
                                <Pill
                                  className="h-3 w-3 text-[var(--accent-primary)]"
                                  aria-hidden="true"
                                />
                                <span>{item.medicament}</span>
                              </span>
                            )}
                            {item.rubrique && (
                              <span className="text-xs text-[var(--text-secondary)]">
                                {item.rubrique}
                              </span>
                            )}
                          </div>
                          <button
                            type="button"
                            onClick={() => openSourceReader(item, idx)}
                            className="text-xs font-medium text-[var(--accent-primary)] hover:underline"
                          >
                            Lire le passage
                          </button>
                        </div>
                        <p className="whitespace-pre-line text-sm leading-relaxed text-[var(--text-primary)]">
                          {fullText}
                        </p>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          )}

          {/* C — Source cliquable pour lire */}
          {!stopAfterA && (
            <div className="rounded-xl border border-[var(--border-subtle)] border-l-4 border-l-indigo-600 bg-indigo-50/40 p-4 shadow-sm">
              <div className="flex items-center gap-2">
                <span className="rounded-md bg-indigo-700 px-2 py-0.5 font-mono text-xs font-bold text-white">
                  C
                </span>
                <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                  Source cliquable pour lire
                </h3>
              </div>
              <p className="mt-1.5 text-xs text-[var(--text-secondary)]">
                Ouvrez directement le document officiel (PDF ANPP / page BDPM) ou lisez l&apos;extrait complet.
              </p>

              {parsedSections?.c && (
                <div className="mt-2.5 whitespace-pre-line rounded-lg border border-indigo-200 bg-[var(--bg-surface)] p-3 text-sm leading-relaxed text-[var(--text-primary)]">
                  {renderTextWithCitations(parsedSections.c, "sec-c")}
                </div>
              )}

              {results.length > 0 ? (
                <ul className="mt-3 space-y-2.5">
                  {results.map((item, idx) => {
                    const id = getItemId(item, idx);
                    const sourceLabel = item.source || "non précisée";
                    const titleOrRubrique = item.titre || item.rubrique || "";
                    return (
                      <li
                        key={`source-${id}-${idx}`}
                        className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-indigo-200 bg-[var(--bg-surface)] p-3"
                      >
                        <div className="space-y-1">
                          <div className="flex flex-wrap items-center gap-2 text-xs">
                            <span className="rounded bg-indigo-700 px-2 py-0.5 font-mono font-semibold text-white">
                              {sourceLabel}
                            </span>
                            {item.medicament && (
                              <span className="font-semibold text-[var(--text-primary)]">
                                {item.medicament}
                              </span>
                            )}
                            <button
                              type="button"
                              onClick={() => openSourceReader(item, idx)}
                              className="font-mono text-indigo-800 underline hover:text-indigo-950"
                            >
                              [{id}]
                            </button>
                          </div>
                          {titleOrRubrique && (
                            <p className="text-xs text-[var(--text-secondary)]">
                              {titleOrRubrique}
                            </p>
                          )}
                        </div>

                        <div className="flex flex-wrap items-center gap-2">
                          <button
                            type="button"
                            onClick={() => openSourceReader(item, idx)}
                            className="inline-flex min-h-[36px] items-center gap-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-1.5 text-xs font-medium text-[var(--text-primary)] hover:bg-[var(--bg-subtle)]"
                          >
                            <BookOpen
                              className="h-3.5 w-3.5 text-indigo-700"
                              aria-hidden="true"
                            />
                            <span>Lire l&apos;extrait</span>
                          </button>
                          {item.url && (
                            <a
                              href={item.url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex min-h-[36px] items-center gap-1.5 rounded-lg bg-[var(--accent-secondary)] px-3 py-1.5 text-xs font-medium text-white hover:opacity-95"
                            >
                              <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                              <span>Ouvrir la source ({sourceLabel})</span>
                            </a>
                          )}
                        </div>
                      </li>
                    );
                  })}
                </ul>
              ) : (
                citedSources.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-2">
                    {citedSources.map((src, idx) => (
                      <button
                        key={`cited-${src}-${idx}`}
                        type="button"
                        onClick={() => openCitationById(`[${src}]`)}
                        className="rounded-md border border-indigo-200 bg-[var(--bg-surface)] px-2.5 py-1 font-mono text-xs font-semibold text-indigo-900 underline hover:bg-indigo-100"
                      >
                        [{src}]
                      </button>
                    ))}
                  </div>
                )
              )}
            </div>
          )}

          {/* D — Confiance & preuves */}
          {!stopAfterA && (
            <div className="rounded-xl border border-[var(--border-subtle)] border-l-4 border-l-emerald-600 bg-emerald-50/40 p-4 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="rounded-md bg-emerald-700 px-2 py-0.5 font-mono text-xs font-bold text-white">
                    D
                  </span>
                  <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                    Confiance &amp; preuves
                  </h3>
                </div>
                <span
                  className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${confidence.badgeClass}`}
                >
                  {confidence.level}
                </span>
              </div>

              <p className="mt-2 text-xs text-[var(--text-secondary)]">{confidence.note}</p>

              {parsedSections?.d && (
                <div className="mt-2.5 whitespace-pre-line rounded-lg border border-emerald-200 bg-[var(--bg-surface)] p-3 text-xs leading-relaxed text-[var(--text-primary)]">
                  {renderTextWithCitations(parsedSections.d, "sec-d")}
                </div>
              )}

              {meta?.profil && (
                <p className="mt-2.5 text-xs text-[var(--text-secondary)]">
                  Périmètre : <strong className="text-[var(--text-primary)]">« {meta.profil} »</strong>
                </p>
              )}
            </div>
          )}

          {/* E — Trace du raisonnement */}
          {!stopAfterA && (
            <div className="rounded-xl border border-[var(--border-subtle)] border-l-4 border-l-slate-700 bg-slate-50/70 p-4 shadow-sm">
              <div className="flex items-center gap-2">
                <span className="rounded-md bg-slate-800 px-2 py-0.5 font-mono text-xs font-bold text-white">
                  E
                </span>
                <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                  Trace du raisonnement (Règle, Graphe, Version / Conflit)
                </h3>
              </div>

              <div className="mt-3 grid gap-3 sm:grid-cols-3 text-xs">
                <div className="rounded-lg border border-[var(--border-subtle)] bg-white p-3">
                  <p className="font-semibold text-[var(--text-secondary)]">1. Règle déclenchée</p>
                  <p className="mt-1 font-mono text-[var(--text-primary)]">
                    {Array.isArray(responseData?.constats) && responseData.constats.length > 0
                      ? cleanDisplayText(String(responseData.constats[0]))
                      : results.length === 0 && validatedAnswer
                        ? "Règle déterministe : Nomenclature / Graphe Pharmeazor"
                        : "Règle RAG Hybride + Vérification citation/chiffres"}
                  </p>
                </div>

                <div className="rounded-lg border border-[var(--border-subtle)] bg-white p-3">
                  <p className="font-semibold text-[var(--text-secondary)]">2. Chemin dans le graphe</p>
                  <p className="mt-1 font-mono text-[var(--text-primary)]">
                    {results.length === 0 && validatedAnswer
                      ? "Spécialité → A_POUR_DCI → Équivalent actif (ANPP)"
                      : `Recherche hybride (${meta?.mode || "hybrid"}, k=${meta?.k || 5})`}
                  </p>
                </div>

                <div className="rounded-lg border border-[var(--border-subtle)] bg-white p-3">
                  <p className="font-semibold text-[var(--text-secondary)]">3. Version ou conflit traité</p>
                  <p className="mt-1 text-[var(--text-primary)]">
                    {warnings.length > 0
                      ? cleanDisplayText(warnings.join(" | "))
                      : "Aucun conflit détecté (statut actif vérifié)"}
                  </p>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {activeSource && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Lecteur d'extrait source"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
        >
          <div className="max-h-[85vh] w-full max-w-2xl overflow-y-auto rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 shadow-xl">
            <div className="flex items-start justify-between gap-3 border-b border-[var(--border-subtle)] pb-3">
              <div>
                <div className="flex items-center gap-2">
                  <FileText
                    className="h-4 w-4 text-[var(--accent-secondary)]"
                    aria-hidden="true"
                  />
                  <h3 className="font-mono text-sm font-bold text-[var(--text-primary)]">
                    [{activeSource.id}]
                  </h3>
                </div>
                {activeSource.titre && (
                  <p className="mt-1 text-sm font-semibold text-[var(--text-primary)]">
                    {activeSource.titre}
                  </p>
                )}
              </div>
              <button
                type="button"
                onClick={() => setActiveSource(null)}
                aria-label="Fermer"
                className="rounded-lg p-1.5 text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>

            <div className="mt-3 flex flex-wrap gap-3 text-xs text-[var(--text-secondary)]">
              <span>Source : {activeSource.source}</span>
              {activeSource.medicament && <span>Médicament : {activeSource.medicament}</span>}
              {activeSource.rubrique && <span>Rubrique : {activeSource.rubrique}</span>}
              <span>Score : {activeSource.score}</span>
              {activeSource.date_collecte && <span>Date : {activeSource.date_collecte}</span>}
            </div>

            <div className="mt-3 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-subtle)]/50 p-3.5">
              <div className="mb-2 flex items-center justify-between gap-2">
                <span className="text-xs font-semibold text-[var(--text-primary)]">
                  Extrait complet
                </span>
                <button
                  type="button"
                  onClick={() => handleCopyText(activeSource.id, activeSource.fullText || "")}
                  className="inline-flex items-center gap-1 rounded border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2.5 py-1 text-xs font-medium text-[var(--text-primary)] hover:bg-[var(--bg-subtle)]"
                >
                  {copiedId === activeSource.id ? (
                    <>
                      <Check className="h-3.5 w-3.5 text-emerald-700" aria-hidden="true" />
                      <span>Copié</span>
                    </>
                  ) : (
                    <>
                      <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Copier</span>
                    </>
                  )}
                </button>
              </div>
              <p className="whitespace-pre-line text-sm leading-relaxed text-[var(--text-primary)]">
                {activeSource.fullText || "Aucun texte intégral disponible pour cet extrait."}
              </p>
            </div>

            {activeSource.url && (
              <div className="mt-4 flex justify-end">
                <a
                  href={activeSource.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-[var(--accent-secondary)] px-4 py-2 text-xs font-semibold text-white hover:opacity-95"
                >
                  <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Ouvrir la source officielle</span>
                </a>
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}