import type { HrCitation } from "../api/hrRag";

interface CitationListProps {
  citations: HrCitation[];
}

/**
 * List the approved HR sources an answer referenced.
 *
 * `distance` is intentionally not shown: it is a retrieval diagnostic, not
 * information a reader can act on.
 */
export function CitationList({ citations }: CitationListProps) {
  if (citations.length === 0) {
    return null;
  }

  return (
    <section className="citations" aria-labelledby="citations-heading">
      <h3 className="citations__heading" id="citations-heading">
        Sources
      </h3>
      <ol className="citations__list">
        {citations.map((citation) => (
          <li className="citation" key={citation.citation_id}>
            <span className="citation__id">[{citation.citation_id}]</span>
            <div className="citation__body">
              <p className="citation__title">{citation.document_title}</p>
              <p className="citation__heading-path">{citation.heading_path}</p>
              <p className="citation__key">{citation.document_key}</p>
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}
