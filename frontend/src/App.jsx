import { useState } from "react";
import { Search, GitBranch, BarChart3 } from "lucide-react";
import SearchPanel from "./components/SearchPanel";
import GraphChainViewer from "./components/GraphChainViewer";
import EvaluationPanel from "./components/EvaluationPanel";

const TABS = [
  { id: "search", label: "Recherche", icon: Search },
  { id: "graph", label: "Graphe Multi-Étapes", icon: GitBranch },
  { id: "evaluation", label: "Évaluation", icon: BarChart3 },
];

export default function App() {
  const [activeTab, setActiveTab] = useState("search");

  return (
    <div className="min-h-screen bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      <header className="border-b border-[var(--border-subtle)] bg-[var(--bg-surface)]">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 py-4 sm:px-6">
          <div>
            <h1 className="text-xl font-bold tracking-tight text-[var(--text-primary)] sm:text-2xl">
              Pharmeazor — Travail des 5 Semaines
            </h1>
            <p className="text-xs text-[var(--text-secondary)]">
              Recherche documentaire, raisonnement multi-étapes et évaluation
            </p>
          </div>

          <nav aria-label="Navigation principale" className="flex flex-wrap gap-2">
            {TABS.map((tab) => {
              const Icon = tab.icon;
              const isActive = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveTab(tab.id)}
                  aria-current={isActive ? "page" : undefined}
                  className={`inline-flex min-h-[44px] items-center gap-2 rounded-lg border px-4 py-2 text-sm font-medium transition-colors ${
                    isActive
                      ? "border-[var(--accent-primary)] bg-[var(--accent-primary)] text-white"
                      : "border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  <Icon className="h-4 w-4" aria-hidden="true" />
                  <span>{tab.label}</span>
                </button>
              );
            })}
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
        {activeTab === "search" && <SearchPanel />}
        {activeTab === "graph" && <GraphChainViewer />}
        {activeTab === "evaluation" && <EvaluationPanel />}
      </main>
    </div>
  );
}
