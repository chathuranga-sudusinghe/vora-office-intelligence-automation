import { useState } from "react";
import { askHrQuestion, HrAskError } from "./api/hrRag";
import type { HrAskFailureKind, HrAskResponse } from "./api/hrRag";
import { AnswerCard } from "./components/AnswerCard";
import { AskForm } from "./components/AskForm";
import { ErrorNotice } from "./components/ErrorNotice";

const DEFAULT_TENANT_ID = "tenant-synthetic";

type ViewState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "answered"; response: HrAskResponse }
  | { status: "failed"; kind: HrAskFailureKind; correlationId: string | null };

/**
 * Page composition and top-level request state.
 *
 * All HTTP work lives in `api/hrRag`; this component only decides what to show.
 */
export function App() {
  const [view, setView] = useState<ViewState>({ status: "idle" });

  async function handleAsk(question: string, tenantId: string) {
    if (view.status === "loading") {
      return;
    }
    setView({ status: "loading" });
    try {
      const response = await askHrQuestion({
        question,
        tenant_id: tenantId,
      });
      setView({ status: "answered", response });
    } catch (error) {
      const failure =
        error instanceof HrAskError
          ? { kind: error.kind, correlationId: error.correlationId }
          : { kind: "unexpected" as const, correlationId: null };
      setView({ status: "failed", ...failure });
    }
  }

  return (
    <div className="page">
      <header className="page__header">
        <h1 className="page__title">OIAP HR Assistant</h1>
        <p className="page__subtitle">
          Ask questions using approved HR knowledge.
        </p>
      </header>

      <main className="page__main">
        <AskForm
          defaultTenantId={DEFAULT_TENANT_ID}
          isLoading={view.status === "loading"}
          onAsk={(question, tenantId) => {
            void handleAsk(question, tenantId);
          }}
        />

        {view.status === "loading" ? (
          <p className="notice notice--loading" role="status">
            Searching approved HR sources&hellip;
          </p>
        ) : null}

        {view.status === "failed" ? (
          <ErrorNotice correlationId={view.correlationId} kind={view.kind} />
        ) : null}

        {view.status === "answered" ? <AnswerCard response={view.response} /> : null}
      </main>

      <footer className="page__footer">
        <p>
          Answers are generated only from HR documents approved for retrieval.
          Always confirm anything consequential with your HR team.
        </p>
      </footer>
    </div>
  );
}
