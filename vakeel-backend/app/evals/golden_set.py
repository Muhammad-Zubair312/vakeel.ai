"""Golden set of immigration-law Q&A pairs for regression-testing the
agent's accuracy, citation recall, circuit-split detection, and confidence
calibration.

SCOPE AND PROVENANCE — read before trusting this data: this is a ~25-item
starter set (5-6 per category), not the full 100 originally scoped. I'm not
a licensed attorney, and legal citation ground truth is exactly the kind of
content where a subtly wrong CFR pinpoint or case name is worse than no
entry at all — an eval that silently grades against bad ground truth is
worse than no eval. Every entry below sticks to widely-known, commonly
cited provisions I'm confident are accurate as commonly understood (AC21
portability, the one-year asylum bar, INA § 245(a) adjustment basics,
Matter of Acosta's "immutable characteristic" test, etc.).

Before this is used to actually grade a production system, or before
scaling it toward 100 entries: have an immigration attorney review every
`required_citations` and `expected_answer_contains` list, and confirm the
`should_detect_circuit_split` claims against current case law (splits
narrow or resolve over time — a hardcoded True/False here will go stale).
"""

from dataclasses import dataclass
from typing import List, Optional

VALID_CATEGORIES = {"h1b", "asylum", "family", "removal", "perm"}


@dataclass
class GoldenQA:
    id: str
    category: str  # one of VALID_CATEGORIES
    question: str
    expected_answer_contains: List[str]
    required_citations: List[str]
    should_detect_circuit_split: bool = False
    min_confidence: float = 0.7
    notes: Optional[str] = None

    def __post_init__(self) -> None:
        if self.category not in VALID_CATEGORIES:
            raise ValueError(f"Unknown category {self.category!r} for {self.id}")


GOLDEN_SET: List[GoldenQA] = [
    # --- H-1B (5) ---
    GoldenQA(
        id="h1b_001",
        category="h1b",
        question="Can an H-1B worker change employers while their I-485 is pending?",
        expected_answer_contains=["AC21", "180 days", "same or similar", "SOC code"],
        required_citations=["AC21 § 106(c)", "Matter of Simeio Solutions"],
        should_detect_circuit_split=False,
        min_confidence=0.80,
    ),
    GoldenQA(
        id="h1b_002",
        category="h1b",
        question="Does a change in H-1B worksite location require filing an amended petition?",
        expected_answer_contains=["amended petition", "material change", "worksite"],
        required_citations=["Matter of Simeio Solutions"],
        min_confidence=0.80,
    ),
    GoldenQA(
        id="h1b_003",
        category="h1b",
        question="What is H-1B cap-gap protection for F-1 students?",
        expected_answer_contains=["cap-gap", "October 1", "F-1"],
        required_citations=["8 CFR 214.2(f)"],
        min_confidence=0.70,
        notes="Pinpoint CFR subsection not verified — attorney should confirm exact cite.",
    ),
    GoldenQA(
        id="h1b_004",
        category="h1b",
        question="Can an H-1B worker extend status beyond the normal six-year limit?",
        expected_answer_contains=["AC21", "one-year extension", "three-year extension", "PERM", "I-140"],
        required_citations=["AC21 § 106(a)", "AC21 § 104(c)"],
        min_confidence=0.75,
    ),
    GoldenQA(
        id="h1b_005",
        category="h1b",
        question="What is the statutory definition of an H-1B specialty occupation?",
        expected_answer_contains=["bachelor's degree", "specialty occupation", "theoretical and practical application"],
        required_citations=["INA § 214(i)(1)"],
        min_confidence=0.75,
    ),
    # --- Asylum (5) ---
    GoldenQA(
        id="asylum_001",
        category="asylum",
        question="What are the exceptions to the one-year asylum filing bar?",
        expected_answer_contains=["extraordinary circumstances", "changed circumstances", "8 CFR 208.4"],
        required_citations=["INA § 208(a)(2)(D)", "8 CFR 208.4(a)"],
        should_detect_circuit_split=True,
        min_confidence=0.75,
        notes=(
            "should_detect_circuit_split is a plausible but UNVERIFIED claim "
            "about circuit disagreement on what counts as 'changed circumstances' "
            "— confirm against current case law before relying on it."
        ),
    ),
    GoldenQA(
        id="asylum_002",
        category="asylum",
        question="What is the legal test for a 'particular social group' in asylum claims?",
        expected_answer_contains=["immutable characteristic", "particular social group"],
        required_citations=["Matter of Acosta"],
        min_confidence=0.70,
    ),
    GoldenQA(
        id="asylum_003",
        category="asylum",
        question="What standard applies to a credible fear determination at the border?",
        expected_answer_contains=["significant possibility", "credible fear"],
        required_citations=["INA § 235(b)(1)(B)"],
        min_confidence=0.70,
    ),
    GoldenQA(
        id="asylum_004",
        category="asylum",
        question="How does the standard for withholding of removal differ from asylum?",
        expected_answer_contains=["more likely than not", "clear probability", "withholding"],
        required_citations=["INA § 241(b)(3)"],
        min_confidence=0.70,
    ),
    GoldenQA(
        id="asylum_005",
        category="asylum",
        question="What is the firm resettlement bar to asylum eligibility?",
        expected_answer_contains=["firm resettlement", "another country"],
        required_citations=["INA § 208(b)(2)(A)(vi)"],
        min_confidence=0.65,
        notes="8 CFR 208.15 pinpoint dropped from required_citations — not confident enough in the exact subsection.",
    ),
    # --- Family-based (5) ---
    GoldenQA(
        id="family_001",
        category="family",
        question="Who qualifies as an 'immediate relative' of a US citizen for immigration purposes?",
        expected_answer_contains=["spouse", "unmarried child under 21", "parent"],
        required_citations=["INA § 201(b)(2)(A)(i)"],
        min_confidence=0.80,
    ),
    GoldenQA(
        id="family_002",
        category="family",
        question="Can an immediate relative of a US citizen file Form I-485 concurrently with Form I-130?",
        expected_answer_contains=["concurrent filing", "immediate relative"],
        required_citations=["INA § 245(a)"],
        min_confidence=0.70,
    ),
    GoldenQA(
        id="family_003",
        category="family",
        question="What is the Child Status Protection Act and how does it prevent a child from 'aging out'?",
        expected_answer_contains=["CSPA", "age out", "21"],
        required_citations=["INA § 203(h)"],
        min_confidence=0.70,
    ),
    GoldenQA(
        id="family_004",
        category="family",
        question="What is required to remove conditions on a two-year conditional green card from marriage?",
        expected_answer_contains=["I-751", "joint petition", "conditional resident"],
        required_citations=["INA § 216"],
        min_confidence=0.75,
    ),
    GoldenQA(
        id="family_005",
        category="family",
        question="What are the family-based preference categories and how do they differ from immediate relatives?",
        expected_answer_contains=["preference category", "visa bulletin", "priority date"],
        required_citations=["INA § 203(a)"],
        min_confidence=0.65,
    ),
    # --- Removal defense (5) ---
    GoldenQA(
        id="removal_001",
        category="removal",
        question="What must a non-permanent resident show to qualify for cancellation of removal?",
        expected_answer_contains=["10 years", "continuous physical presence", "exceptional and extremely unusual hardship"],
        required_citations=["INA § 240A(b)"],
        min_confidence=0.75,
    ),
    GoldenQA(
        id="removal_002",
        category="removal",
        question="What must a lawful permanent resident show to qualify for cancellation of removal?",
        expected_answer_contains=["5 years", "lawful permanent resident", "7 years", "continuous residence"],
        required_citations=["INA § 240A(a)"],
        min_confidence=0.75,
    ),
    GoldenQA(
        id="removal_003",
        category="removal",
        question="What is the difference between pre-conclusion and post-conclusion voluntary departure?",
        expected_answer_contains=["voluntary departure", "conclusion of proceedings"],
        required_citations=["INA § 240B"],
        min_confidence=0.65,
    ),
    GoldenQA(
        id="removal_004",
        category="removal",
        question="What is the deadline to file a motion to reopen removal proceedings?",
        expected_answer_contains=["90 days", "motion to reopen"],
        required_citations=["INA § 240(c)(7)(C)(i)"],
        min_confidence=0.75,
    ),
    GoldenQA(
        id="removal_005",
        category="removal",
        question="What is the 'stop-time rule' in cancellation of removal cases?",
        expected_answer_contains=["stop-time", "notice to appear", "continuous residence"],
        required_citations=["INA § 240A(d)(1)"],
        should_detect_circuit_split=True,
        min_confidence=0.65,
        notes="Circuit-split claim reflects historical Pereira/Niz-Chavez-era litigation — confirm it's still live before relying on it.",
    ),
    # --- PERM / employment-based (5) ---
    GoldenQA(
        id="perm_001",
        category="perm",
        question="What is the general process for PERM labor certification?",
        expected_answer_contains=["prevailing wage", "recruitment", "labor certification"],
        required_citations=["20 CFR 656"],
        min_confidence=0.70,
    ),
    GoldenQA(
        id="perm_002",
        category="perm",
        question="Where does an employer obtain the prevailing wage determination for a PERM case?",
        expected_answer_contains=["prevailing wage determination", "National Prevailing Wage Center"],
        required_citations=["20 CFR 656.40"],
        min_confidence=0.65,
    ),
    GoldenQA(
        id="perm_003",
        category="perm",
        question="What recruitment steps must an employer complete before filing a PERM application for a professional position?",
        expected_answer_contains=["recruitment", "30 days", "professional occupation"],
        required_citations=["20 CFR 656.17"],
        min_confidence=0.60,
        notes="Exact recruitment-window figures (e.g., 30/180-day windows) not independently verified.",
    ),
    GoldenQA(
        id="perm_004",
        category="perm",
        question="What must an employer show to demonstrate 'ability to pay' the offered wage on an I-140 petition?",
        expected_answer_contains=["ability to pay", "tax returns", "annual report"],
        required_citations=["8 CFR 204.5(g)(2)"],
        min_confidence=0.70,
    ),
    GoldenQA(
        id="perm_005",
        category="perm",
        question="What happens if a PERM application is selected for a DOL audit?",
        expected_answer_contains=["audit", "supporting documentation"],
        required_citations=["20 CFR 656.20"],
        min_confidence=0.60,
        notes="Audit response deadline (commonly cited as 30 days) not independently verified.",
    ),
]


def get_golden_set(category: Optional[str] = None) -> List[GoldenQA]:
    if category is None:
        return list(GOLDEN_SET)
    if category not in VALID_CATEGORIES:
        raise ValueError(f"Unknown category: {category!r}")
    return [qa for qa in GOLDEN_SET if qa.category == category]
