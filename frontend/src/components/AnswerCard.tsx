import type { HrAskResponse } from "../api/hrRag";
import { CitationList } from "./CitationList";

interface AnswerCardProps {
  response: HrAskResponse;
}

const INSUFFICIENT_EVIDENCE_NOTE =
  "The approved HR sources did not contain enough information to answer this question. " +
  "This is not an error: nothing was invented to fill the gap.";

/**
 * Render one grounded answer and its sources.
 *
 * The answer is rendered as plain text. No Markdown or HTML is interpreted, so
 * model output can never inject markup into the page.
 */
export function AnswerCard({ response }: AnswerCardProps) {
  const insufficient = response.insufficient_evidence;

  return (
    <article className="answer" aria-live="polite">
      <header className="answer__header">
        <h2 className="answer__heading">Answer</h2>
        <span
          className={insufficient ? "badge badge--caution" : "badge badge--grounded"}
        >
          {insufficient ? "Insufficient evidence" : "Grounded in approved sources"}
        </span>
      </header>

      <p className="answer__text">{response.answer}</p>

      {insufficient ? (
        <p className="answer__note">{INSUFFICIENT_EVIDENCE_NOTE}</p>
      ) : null}

      <CitationList citations={response.citations} />
    </article>
  );
}
