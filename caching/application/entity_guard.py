"""Anti-false-positive guard: extracts the critical entities of a question.

A high similarity score does not guarantee two questions mean the same thing:
"the price in 2023" and "the price in 2024" are very close for an embedding model,
but must never share a cached answer.

This module extracts, with deterministic regex rules, the elements that change the
meaning of a question: dates, months, amounts, relative periods, quarters and
identifiers. French and English are covered. No external dependency, so it is
fast and unit-testable without network or models.
"""

from __future__ import annotations

import re

from caching.entities.question import CriticalEntities

# --- Absolute dates -------------------------------------------------------
_YEAR_RE = re.compile(r"\b(19|20)\d{2}\b")
_DATE_ISO_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_DATE_NUMERIC_RE = re.compile(r"\b\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4}\b")
_MONTH_YEAR_RE = re.compile(r"\b\d{1,2}[/\-]\d{4}\b")

_MONTHS_FR = (
    "janvier|février|fevrier|mars|avril|mai|juin|juillet|août|aout|"
    "septembre|octobre|novembre|décembre|decembre"
)
# "may" is deliberately left out: it is far more often the English modal verb.
_MONTHS_EN = "january|february|march|april|june|july|august|september|october|november|december"
_MONTHS = f"{_MONTHS_FR}|{_MONTHS_EN}"

_DAY_MONTH_RE = re.compile(rf"\b\d{{1,2}}\s+(?:{_MONTHS})\b", re.IGNORECASE)
_MONTH_DAY_RE = re.compile(rf"\b(?:{_MONTHS})\s+\d{{1,2}}\b", re.IGNORECASE)
_MONTH_RE = re.compile(rf"\b(?:{_MONTHS})\b", re.IGNORECASE)

# --- Amounts --------------------------------------------------------------
# Number followed by a currency: 100€, 100 euros, 1 200,50 EUR, 100 dt, 1,000 USD.
# No trailing \b after symbols (€, $): they are not word characters.
_AMOUNT_SUFFIX_RE = re.compile(
    r"\b\d[\d\s.,]*\s?" r"(?:€|\$|£|eur\b|euros?\b|usd\b|dollars?\b|dt\b|tnd\b|dinars?\b)",
    re.IGNORECASE,
)
# Currency symbol first: $50, €120, £9.99.
_AMOUNT_PREFIX_RE = re.compile(r"[$€£]\s?\d[\d.,]*")

# --- Relative periods -----------------------------------------------------
_RELATIVE_PERIODS = [
    # French
    r"aujourd'?hui",
    r"hier",
    r"demain",
    r"cette semaine",
    r"la semaine derni[eè]re",
    r"la semaine prochaine",
    r"ce mois-?ci",
    r"le mois dernier",
    r"le mois prochain",
    r"ce trimestre",
    r"le trimestre dernier",
    r"le trimestre prochain",
    r"cette ann[ée]e",
    r"l'ann[ée]e derni[eè]re",
    r"l'ann[ée]e prochaine",
    r"actuellement",
    r"en ce moment",
    # English
    r"today",
    r"yesterday",
    r"tomorrow",
    r"this week",
    r"last week",
    r"next week",
    r"this month",
    r"last month",
    r"next month",
    r"this quarter",
    r"last quarter",
    r"next quarter",
    r"this year",
    r"last year",
    r"next year",
    r"currently",
    r"right now",
    r"at the moment",
]
_PERIOD_RE = re.compile("|".join(_RELATIVE_PERIODS), re.IGNORECASE)
# Quarters: Q1..Q4 / T1..T4 (case-sensitive on purpose: "q3" in prose is rarer than "Q3").
_QUARTER_RE = re.compile(r"\b[QT][1-4]\b")

# --- Identifiers ----------------------------------------------------------
# Prefixed numbers: #4521, n° 88231, CMD-4521, REF-5589, order 123, facture 456.
# No \b before "#": it is not a word character.
_IDENTIFIER_RE = re.compile(
    r"(?:#|\bn[°o]\s?|\bcmd-?|\bref-?|\border-?|\binvoice-?|\bfacture-?)\s?\d{3,}\b",
    re.IGNORECASE,
)
# Letter-prefixed codes: INV-20931, ORD-77120, TKT4412 (uppercase only, 3+ digits).
_GENERIC_ID_RE = re.compile(r"\b[A-Z]{2,5}-?\d{3,}\b")


def extract_critical_entities(text: str) -> CriticalEntities:
    """Extract the critical entities of a question.

    Returns an immutable, normalized object (lowercase, no spaces) so that two
    questions can be compared strictly.
    """
    if not text or not text.strip():
        return CriticalEntities()

    s = text.strip()

    dates: set[str] = set()
    dates.update(m.group(0) for m in _YEAR_RE.finditer(s))
    dates.update(m.group(0) for m in _DATE_ISO_RE.finditer(s))
    dates.update(m.group(0).lower() for m in _DATE_NUMERIC_RE.finditer(s))
    dates.update(m.group(0).lower() for m in _MONTH_YEAR_RE.finditer(s))
    dates.update(" ".join(m.group(0).lower().split()) for m in _DAY_MONTH_RE.finditer(s))
    dates.update(" ".join(m.group(0).lower().split()) for m in _MONTH_DAY_RE.finditer(s))

    amounts: set[str] = set()
    for rx in (_AMOUNT_SUFFIX_RE, _AMOUNT_PREFIX_RE):
        for m in rx.finditer(s):
            amounts.add(re.sub(r"\s+", "", m.group(0).lower()))

    periods: set[str] = set()
    for m in _PERIOD_RE.finditer(s):
        periods.add(" ".join(m.group(0).lower().split()))
    periods.update(m.group(0).lower() for m in _MONTH_RE.finditer(s))
    periods.update(m.group(0).lower() for m in _QUARTER_RE.finditer(s))

    identifiers: set[str] = set()
    for m in _IDENTIFIER_RE.finditer(s):
        digits = re.sub(r"\D", "", m.group(0))
        if digits:
            identifiers.add(digits)
    for m in _GENERIC_ID_RE.finditer(s):
        identifiers.add(m.group(0).replace("-", "").upper())

    return CriticalEntities(
        dates=frozenset(dates),
        amounts=frozenset(amounts),
        periods=frozenset(periods),
        identifiers=frozenset(identifiers),
    )
