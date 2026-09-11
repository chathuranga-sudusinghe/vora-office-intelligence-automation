import { useEffect, useRef, useState } from "react";
import { useAuth } from "../auth/useAuth";
import { askHrQuestion, HrAskError } from "../api/hrRag";
import type { HrAskFailureKind } from "../api/hrRag";
import { ChatComposer } from "./ChatComposer";
import { ChatMessage } from "./ChatMessage";
import type { ChatTurn } from "./ChatMessage";
import { ErrorNotice } from "./ErrorNotice";
import { ThemeSelector } from "./ThemeSelector";
import type { ThemePreference } from "../theme";

/**
 * Fixed internal routing value for this public demo. It selects which tenant's
 * approved HR documents are searched. It is not sign-in, grants no access
 * rights, and is deliberately not editable by the reader.
 */
const TENANT_ID = "tenant-synthetic";

interface Failure {
  kind: HrAskFailureKind;
  correlationId: string | null;
}

/**
 * Conversational HR assistant.
 *
 * Every turn is kept in state for the browser session, so the transcript grows
 * rather than being replaced. Each question is still an independent call to
 * `POST /api/v1/hr/ask`: no prior turns are sent, because the backend has no
 * conversation memory and grounds each answer only in retrieved HR sources.
 */
interface AssistantAppProps {
  preference: ThemePreference;
  onThemeChange: (preference: ThemePreference) => void;
}

export function AssistantApp({ preference, onThemeChange }: AssistantAppProps) {
  const auth = useAuth();
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [failure, setFailure] = useState<Failure | null>(null);
  const endOfTranscript = useRef<HTMLDivElement>(null);
  const nextTurnId = useRef(0);

  useEffect(() => {
    endOfTranscript.current?.scrollIntoView({ block: "end" });
  }, [turns, isLoading, failure]);

  function createTurnId(): string {
    nextTurnId.current += 1;
    return `turn-${nextTurnId.current}`;
  }

  async function handleAsk(question: string) {
    if (isLoading) {
      return;
    }
    setFailure(null);
    setTurns((previous) => [
      ...previous,
      { id: createTurnId(), role: "user", question },
    ]);
    setIsLoading(true);

    try {
      const response = await askHrQuestion({
        question,
        tenant_id: TENANT_ID,
      });
      setTurns((previous) => [
        ...previous,
        { id: createTurnId(), role: "assistant", response },
      ]);
    } catch (error) {
      if (error instanceof HrAskError && error.kind === "unauthenticated") {
        auth.handleUnauthorized();
        return;
      }
      if (error instanceof HrAskError && error.kind === "forbidden") {
        auth.handleForbidden();
        return;
      }
      // The failed turn keeps the reader's question visible, so the transcript
      // still shows what was asked when the answer could not be produced.
      setFailure(
        error instanceof HrAskError
          ? { kind: error.kind, correlationId: error.correlationId }
          : { kind: "unexpected", correlationId: null },
      );
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div className="app-shell">
      <aside className="sidebar" aria-label="OIAP workspace">
        <div className="brand">
          <img className="brand__mark" src="/brand/vora-v.png" alt="Vora Technologies" width="248" height="250" />
          <span className="brand__text">
            <span className="brand__heading"><strong>OIAP</strong>{" "}<span className="brand__descriptor">Intelligence workspace</span></span>
            <small>Powered by Vora</small>
          </span>
        </div>

        <nav className="product-nav" aria-label="Product">
          <p className="product-nav__label">Workspace</p>
          <div className="product-nav__item product-nav__item--active" aria-current="page">
            <span className="product-nav__icon" aria-hidden="true">✦</span>
            <span>
              <strong>HR Knowledge</strong>
              <small>Grounded answers</small>
            </span>
          </div>
        </nav>

        <div className="sidebar__spacer" />

        <section className="trust-panel" aria-labelledby="trust-title">
          <span className="trust-panel__icon" aria-hidden="true">✓</span>
          <div>
            <h2 id="trust-title">Grounded by design</h2>
            <p>Answers use only approved HR knowledge and show their sources.</p>
          </div>
        </section>

        <ThemeSelector preference={preference} onChange={onThemeChange} />
      </aside>

      <section className="workspace">
        <header className="page__header">
          <div>
            <h1 className="page__title">Vora</h1>
            <p className="page__subtitle">AI Assistant</p>
          </div>
          <div className="user-session" aria-label="Current user">
            <span className="user-session__name">{auth.principal?.display_name}</span>
            <button className="user-session__logout" disabled={auth.isSubmitting} onClick={() => void auth.logout()} type="button">Logout</button>
          </div>
        </header>

        <main className="chat">
          <div className="chat__transcript" role="log" aria-label="Conversation">
            {turns.length === 0 && !isLoading ? (
              <section className="chat__empty">
                <span className="chat__empty-icon" aria-hidden="true">✦</span>
                <h2>How can I help today?</h2>
                <p>
                  Ask a question to begin. Every answer is drawn only from approved
                  HR documents, and its sources are listed underneath.
                </p>
                <div className="chat__example" aria-hidden="true">
                  Try asking about leave, remote work, expenses, or probation.
                </div>
              </section>
            ) : null}

            {turns.map((turn) => (
              <ChatMessage key={turn.id} turn={turn} />
            ))}

            {isLoading ? (
              <div className="message message--pending" role="status">
                <span className="pending-indicator" aria-hidden="true">
                  <i />
                  <i />
                  <i />
                </span>
                Searching approved HR sources&hellip;
              </div>
            ) : null}

            {failure === null ? null : (
              <ErrorNotice
                correlationId={failure.correlationId}
                kind={failure.kind}
              />
            )}

            <div ref={endOfTranscript} />
          </div>

          <ChatComposer
            isLoading={isLoading}
            onAsk={(question) => {
              void handleAsk(question);
            }}
          />
        </main>

      </section>
    </div>
  );
}
