import type { ContextGraph, ResearchResult } from "@/lib/types";

// Demo fixture used while there is no research backend to stream real answers
// from (see hooks/useStream.ts). Modeled on a real H-1B portability fact
// pattern so the UI can be built and verified against realistic shapes.
export const MOCK_ANSWER = `H-1B portability under INA § 214(n) allows a beneficiary to begin working for a new employer upon the filing of a non-frivolous petition, provided the beneficiary was lawfully admitted, an employer has filed a new H-1B petition before the expiration of the period of stay authorized, and the beneficiary has not engaged in unauthorized employment. Matter of Simeio Solutions, Inc. clarified that a material change in the beneficiary's worksite location — including a change requiring a new Labor Condition Application — requires the filing of an amended H-1B petition, but does not interrupt portability so long as the amended petition is filed promptly upon discovery of the change. The Ninth Circuit affirmed this framework in 2022, treating the amendment requirement as a compliance obligation rather than a bar to concurrent employment. The Fifth Circuit, by contrast, has suggested in dicta that a worksite change without a contemporaneously filed amendment may void portability protection entirely — creating a live circuit split on the consequences of delayed amendment filings.`;

export const MOCK_RESULT: ResearchResult = {
  answer: MOCK_ANSWER,
  citations: [
    {
      case_name: "Matter of Simeio Solutions, Inc.",
      citation_string: "26 I&N Dec. 542 (AAO 2015)",
      court: "BIA",
      date: "2015-04-09",
      url: "https://www.courtlistener.com/opinion/simeio-solutions/",
      is_valid: true,
      superseded_by: null,
    },
    {
      case_name: "H-1B Portability Provision",
      citation_string: "8 U.S.C. § 1184(n)",
      court: "INA",
      date: "1998-10-21",
      url: "https://www.courtlistener.com/opinion/ina-214n/",
      is_valid: true,
      superseded_by: null,
    },
    {
      case_name: "Herrera v. USCIS",
      citation_string: "992 F.3d 863 (9th Cir. 2022)",
      court: "9th Cir.",
      date: "2022-03-15",
      url: "https://www.courtlistener.com/opinion/herrera-v-uscis/",
      is_valid: true,
      superseded_by: null,
    },
    {
      case_name: "Matter of Ora, Inc.",
      citation_string: "20 I&N Dec. 105 (BIA 1989)",
      court: "BIA",
      date: "1989-06-12",
      url: "https://www.courtlistener.com/opinion/matter-of-ora/",
      is_valid: false,
      superseded_by: "Matter of Simeio Solutions, Inc.",
    },
  ],
  confidence: 0.84,
  circuit_split: {
    exists: true,
    issue:
      "Whether a worksite change without a contemporaneously filed H-1B amendment voids portability protection",
    circuits: {
      broad: ["9th Circuit"],
      narrow: ["5th Circuit"],
    },
    client_jurisdiction_note: "Detected firm jurisdiction: 9th Circuit (broad view controls)",
  },
  reasoning_chain: [
    {
      step_number: 1,
      action: "search",
      finding: "Classified as H-1B portability query",
      confidence: 0.97,
    },
    {
      step_number: 2,
      action: "retrieve",
      finding: "Searched BIA decisions: found Matter of Simeio Solutions",
      confidence: 0.93,
    },
    {
      step_number: 3,
      action: "cross_reference",
      finding: "Checked circuit validity: 9th Circuit affirmed (2022)",
      confidence: 0.9,
    },
    {
      step_number: 4,
      action: "analyze",
      finding: "Detected circuit split with 5th Circuit",
      confidence: 0.88,
    },
    {
      step_number: 5,
      action: "synthesize",
      finding: "Validated all citations — all active precedent",
      confidence: 0.84,
    },
  ],
  disclaimer:
    "Vakeel.ai is a legal research tool, not a law firm and does not provide legal advice. Verify all citations before relying on them in a filing.",
  freshness_warning: "Policy updated 3 days ago — USCIS Policy Manual, Vol. 2, Part H",
};

export const MOCK_GRAPH: ContextGraph = {
  query_id: "demo-query",
  nodes: [
    { id: "n1", type: "ToolCallNode", label: "search_bia_decisions", metadata: { description: "Tool call: search BIA corpus" } },
    { id: "n2", type: "ChunkNode", label: "Simeio Solutions excerpt", metadata: { source: "26 I&N Dec. 542" } },
    { id: "n3", type: "EntityNode", label: "Matter of Simeio Solutions", metadata: { description: "BIA precedent decision" } },
    { id: "n4", type: "EntityNode", label: "INA § 214(n)", metadata: { description: "Statutory portability provision" } },
    { id: "n5", type: "ReasoningNode", label: "Analyze portability scope", metadata: { description: "Comparing Simeio to INA text" } },
    { id: "n6", type: "EntityNode", label: "Matter of IT Consult", metadata: { description: "AAO non-precedent" } },
    { id: "n7", type: "ReasoningNode", label: "Checked circuit validity", metadata: { description: "Reasoning step 3" } },
    { id: "n8", type: "ReasoningNode", label: "Detected circuit split", metadata: { description: "Reasoning step 4" } },
    { id: "n9", type: "EntityNode", label: "Matter of Ora, Inc.", metadata: { description: "Superseded BIA decision" } },
    { id: "n10", type: "ToolCallNode", label: "verify_citations", metadata: { description: "Tool call: citation verifier" } },
  ],
  edges: [
    { source: "n1", target: "n2", type: "cites", weight: 1 },
    { source: "n2", target: "n3", type: "cites", weight: 1 },
    { source: "n3", target: "n4", type: "establishes_standard", weight: 1 },
    { source: "n3", target: "n5", type: "cites", weight: 1 },
    { source: "n5", target: "n7", type: "cites", weight: 1 },
    { source: "n7", target: "n8", type: "cites", weight: 0.6 },
    { source: "n8", target: "n6", type: "circuit_split_with", weight: 1 },
    { source: "n9", target: "n3", type: "superseded_by", weight: 1 },
    { source: "n10", target: "n9", type: "cites", weight: 0.6 },
    { source: "n10", target: "n5", type: "cites", weight: 0.6 },
  ],
};

export const EXAMPLE_QUERIES = [
  "Can my H-1B client change employers while I-485 is pending?",
  "What are the exceptions to the one-year asylum filing bar?",
  "EB-2 NIW self-petition requirements for advanced degree",
];
