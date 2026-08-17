import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";
import type { HrAskResponse } from "./api/hrRag";

const GROUNDED_RESPONSE: HrAskResponse = {
  answer: "Employees receive twenty-one working days of annual leave. [S1]",
  citations: [
    {
      citation_id: "S1",
      document_key: "HR-SYNTHETIC-LEAVE-001",
      document_title: "Synthetic Annual Leave Policy",
      heading_path: "Synthetic Annual Leave Policy > Entitlement",
      chunk_index: 0,
      distance: 0.12,
    },
  ],
  insufficient_evidence: false,
};

const INSUFFICIENT_RESPONSE: HrAskResponse = {
  answer: "I do not have enough approved HR information to answer this question.",
  citations: [],
  insufficient_evidence: true,
};

function mockJsonFetch(body: unknown, status = 200): void {
  vi.stubGlobal(
    "fetch",
    vi.fn(
      async () =>
        new Response(JSON.stringify(body), {
          status,
          headers: {
            "Content-Type": "application/json",
            "X-Correlation-ID": "correlation-1",
          },
        }),
    ),
  );
}

async function ask(question: string): Promise<void> {
  const user = userEvent.setup();
  await user.type(screen.getByLabelText(/your hr question/i), question);
  await user.click(screen.getByRole("button", { name: /ask hr/i }));
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("App", () => {
  it("shows the assistant header and a synthetic default tenant", () => {
    render(<App />);

    expect(
      screen.getByRole("heading", { name: "OIAP HR Assistant" }),
    ).toBeInTheDocument();
    expect(screen.getByLabelText(/tenant id/i)).toHaveValue("tenant-synthetic");
  });

  it("cannot submit a blank or whitespace-only question", async () => {
    mockJsonFetch(GROUNDED_RESPONSE);
    render(<App />);

    const submit = screen.getByRole("button", { name: /ask hr/i });
    expect(submit).toBeDisabled();

    const user = userEvent.setup();
    await user.type(screen.getByLabelText(/your hr question/i), "   ");
    expect(submit).toBeDisabled();
    expect(fetch).not.toHaveBeenCalled();
  });

  it("renders a grounded answer and its citations", async () => {
    mockJsonFetch(GROUNDED_RESPONSE);
    render(<App />);

    await ask("How many annual leave days do employees receive?");

    expect(await screen.findByText(GROUNDED_RESPONSE.answer)).toBeInTheDocument();
    expect(screen.getByText(/grounded in approved sources/i)).toBeInTheDocument();
    expect(screen.getByText("[S1]")).toBeInTheDocument();
    expect(screen.getByText("Synthetic Annual Leave Policy")).toBeInTheDocument();
    expect(
      screen.getByText("Synthetic Annual Leave Policy > Entitlement"),
    ).toBeInTheDocument();
    expect(screen.getByText("HR-SYNTHETIC-LEAVE-001")).toBeInTheDocument();
  });

  it("sends the question and tenant the user entered", async () => {
    mockJsonFetch(GROUNDED_RESPONSE);
    render(<App />);

    await ask("  How much leave?  ");

    const [, init] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit];
    expect(JSON.parse(String(init.body))).toEqual({
      question: "How much leave?",
      tenant_id: "tenant-synthetic",
    });
  });

  it("presents insufficient evidence as a normal outcome, not a failure", async () => {
    mockJsonFetch(INSUFFICIENT_RESPONSE);
    render(<App />);

    await ask("What is the visitor parking policy?");

    expect(await screen.findByText(/insufficient evidence/i)).toBeInTheDocument();
    expect(
      screen.getByText(/did not contain enough information/i),
    ).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(
      screen.queryByRole("heading", { name: /^sources$/i }),
    ).not.toBeInTheDocument();
  });

  it("shows a safe message and no backend detail when the API fails", async () => {
    const leakMarker = "internal-backend-detail";
    mockJsonFetch({ error: { message: leakMarker, code: "HTTP_502" } }, 502);
    render(<App />);

    await ask("How much leave?");

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/could not produce a grounded answer/i);
    expect(alert).toHaveTextContent(/correlation-1/);
    expect(document.body.textContent).not.toContain(leakMarker);
    expect(document.body.textContent).not.toContain("HTTP_502");
  });

  it("shows a safe message when the backend is unreachable", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => {
        throw new TypeError("Failed to fetch");
      }),
    );
    render(<App />);

    await ask("How much leave?");

    expect(await screen.findByRole("alert")).toHaveTextContent(
      /could not be reached/i,
    );
  });

  it("blocks duplicate submissions while a request is in flight", async () => {
    let release: (() => void) | undefined;
    const pending = new Promise<void>((resolve) => {
      release = resolve;
    });
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => {
        await pending;
        return new Response(JSON.stringify(GROUNDED_RESPONSE), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }),
    );
    render(<App />);

    await ask("How much leave?");

    expect(await screen.findByRole("status")).toHaveTextContent(
      /searching approved hr sources/i,
    );
    const submit = screen.getByRole("button", { name: /asking/i });
    expect(submit).toBeDisabled();

    release?.();
    await waitFor(() => {
      expect(screen.getByText(GROUNDED_RESPONSE.answer)).toBeInTheDocument();
    });
    expect(fetch).toHaveBeenCalledTimes(1);
  });
});
