import { useState } from "react";
import type { FormEvent } from "react";
import { MAX_QUESTION_LENGTH, MAX_TENANT_ID_LENGTH } from "../api/hrRag";

interface AskFormProps {
  isLoading: boolean;
  defaultTenantId: string;
  onAsk: (question: string, tenantId: string) => void;
}

/**
 * Collect one HR question and the tenant to route it to.
 *
 * Blank and whitespace-only questions are rejected before a request is made,
 * matching the backend contract rather than relying on a round trip.
 */
export function AskForm({ isLoading, defaultTenantId, onAsk }: AskFormProps) {
  const [question, setQuestion] = useState("");
  const [tenantId, setTenantId] = useState(defaultTenantId);

  const trimmedQuestion = question.trim();
  const trimmedTenantId = tenantId.trim();
  const canSubmit =
    !isLoading && trimmedQuestion.length > 0 && trimmedTenantId.length > 0;

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canSubmit) {
      return;
    }
    onAsk(trimmedQuestion, trimmedTenantId);
  }

  return (
    <form className="ask-form" onSubmit={handleSubmit}>
      <div className="field">
        <label className="field__label" htmlFor="tenant-id">
          Tenant ID
        </label>
        <input
          className="field__input"
          disabled={isLoading}
          id="tenant-id"
          maxLength={MAX_TENANT_ID_LENGTH}
          name="tenant_id"
          onChange={(event) => setTenantId(event.target.value)}
          type="text"
          value={tenantId}
        />
        <p className="field__hint">
          Temporary internal routing for this MVP. It selects which tenant&rsquo;s
          approved HR documents are searched. It is not sign-in and grants no
          access rights.
        </p>
      </div>

      <div className="field">
        <label className="field__label" htmlFor="question">
          Your HR question
        </label>
        <textarea
          className="field__input field__input--textarea"
          disabled={isLoading}
          id="question"
          maxLength={MAX_QUESTION_LENGTH}
          name="question"
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="How many annual leave days do employees receive?"
          rows={4}
          value={question}
        />
        <p className="field__hint">
          {trimmedQuestion.length}/{MAX_QUESTION_LENGTH} characters
        </p>
      </div>

      <button className="button" disabled={!canSubmit} type="submit">
        {isLoading ? "Asking…" : "Ask HR"}
      </button>
    </form>
  );
}
