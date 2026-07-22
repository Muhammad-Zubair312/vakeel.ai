import type { ResearchQuery, ResearchResult, SavedCitation } from "@/lib/types";

function escapeHtml(value: string) {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

// Opens a print-formatted window so the user can save it as a PDF via their
// browser's print dialog — no server-side PDF rendering exists yet.
export function exportQueriesToPdf(
  queries: ResearchQuery[],
  resultsByQueryId: Record<string, ResearchResult>
) {
  const printWindow = window.open("", "_blank");
  if (!printWindow) return;

  const sections = queries
    .map((query) => {
      const result = resultsByQueryId[query.id];
      const citations = result?.citations
        .map(
          (c) =>
            `<li>${escapeHtml(c.case_name)} — ${escapeHtml(c.citation_string)} (${escapeHtml(c.court)})</li>`
        )
        .join("") ?? "";

      return `
        <section>
          <h2>${escapeHtml(query.query)}</h2>
          <p class="meta">${new Date(query.created_at).toLocaleString()} &middot; ${
            result ? `${Math.round(result.confidence * 100)}% confident` : "No result"
          }</p>
          ${result ? `<p class="answer">${escapeHtml(result.answer)}</p>` : ""}
          ${citations ? `<h3>Citations</h3><ul>${citations}</ul>` : ""}
        </section>
      `;
    })
    .join("<hr />");

  printWindow.document.write(`
    <html>
      <head>
        <title>Vakeel.ai — Research History Export</title>
        <style>
          body { font-family: Georgia, serif; color: #111; padding: 40px; max-width: 720px; margin: 0 auto; }
          h1 { font-size: 20px; }
          h2 { font-size: 16px; margin-bottom: 4px; }
          h3 { font-size: 13px; margin-bottom: 4px; }
          .meta { font-size: 12px; color: #555; margin-top: 0; }
          .answer { font-size: 13px; line-height: 1.6; }
          ul { font-size: 12px; }
          hr { border: none; border-top: 1px solid #ddd; margin: 24px 0; }
        </style>
      </head>
      <body>
        <h1>Vakeel.ai Research History</h1>
        ${sections}
      </body>
    </html>
  `);
  printWindow.document.close();
  printWindow.focus();
  printWindow.print();
}

function csvCell(value: string) {
  const escaped = value.replace(/"/g, '""');
  return `"${escaped}"`;
}

export function exportCitationsToCsv(citations: SavedCitation[]) {
  const header = ["Case Name", "Citation", "Court", "Date Saved", "Notes", "Tags"];
  const rows = citations.map((c) => [
    c.case_name,
    c.citation_string,
    c.court,
    new Date(c.saved_at).toLocaleDateString(),
    c.notes,
    c.tags.join("; "),
  ]);

  const csv = [header, ...rows].map((row) => row.map(csvCell).join(",")).join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `vakeel-citations-${new Date().toISOString().slice(0, 10)}.csv`;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

export function formatBluebookCitation(caseName: string, citationString: string) {
  return `${caseName}, ${citationString}.`;
}
