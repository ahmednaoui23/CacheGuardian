"""Garde-fou anti-faux-positifs : extrait les entités critiques d'une question.

C'est le cœur différenciant du projet. Un score de similarité sémantique élevé
ne garantit pas que deux questions ont le même sens exact : "le tarif en 2023"
et "le tarif en 2024" sont très proches vectoriellement, mais ne doivent JAMAIS
être confondues par le cache.

Ce module extrait, par règles déterministes (regex), les éléments qui changent
le sens d'une question : dates, montants, périodes relatives, identifiants.
Zéro dépendance externe -> testable unitairement, rapide, sans réseau.
"""
from __future__ import annotations

import re

from caching.entities.question import CriticalEntities

# --- Dates absolues : 2023, 2023-05, 05/2023, 12/05/2023, 5 mai 2023 ---
_YEAR_RE = re.compile(r"\b(19|20)\d{2}\b")
_DATE_NUMERIC_RE = re.compile(r"\b\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4}\b")
_MONTH_YEAR_RE = re.compile(r"\b\d{1,2}[/\-]\d{4}\b")
_MONTH_NAMES = (
    "janvier|février|fevrier|mars|avril|mai|juin|juillet|août|aout|"
    "septembre|octobre|novembre|décembre|decembre"
)
_DATE_TEXT_RE = re.compile(rf"\b\d{{1,2}}\s+(?:{_MONTH_NAMES})\b", re.IGNORECASE)

# --- Montants : 100€, 100 euros, $100, 1 200,50 EUR, 100 dt, 100 tnd ---
# Note: pas de \b final car les symboles monétaires (€, $) ne sont pas des
# caractères de mot, donc \b échouerait en fin de chaîne ou avant un espace.
_AMOUNT_RE = re.compile(
    r"\b\d[\d\s.,]*\s?"
    r"(?:€|\$|eur\b|euros?\b|usd\b|dollars?\b|dt\b|tnd\b|dinars?\b)",
    re.IGNORECASE,
)

# --- Périodes relatives : ce trimestre, l'année dernière, ce mois-ci, hier, aujourd'hui ---
_RELATIVE_PERIODS = [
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
]
_PERIOD_RE = re.compile("|".join(_RELATIVE_PERIODS), re.IGNORECASE)

# --- Identifiants : numéros de commande, référence, compte (ex: #4521, CMD-4521, REF12345) ---
# Note: pas de \b avant "#" (symbole non-mot -> \b y échoue après un espace).
_IDENTIFIER_RE = re.compile(
    r"(?:#|\bn[°o]\s?|\bcmd-?|\bref-?|\border-?|\binvoice-?|\bfacture-?)\s?\d{3,}\b",
    re.IGNORECASE,
)


def extract_critical_entities(text: str) -> CriticalEntities:
    """Extrait les entités critiques d'un texte de question.

    Retourne un objet immuable normalisé (minuscules, espaces réduits) pour
    permettre une comparaison stricte fiable entre deux questions.
    """
    if not text or not text.strip():
        return CriticalEntities()

    normalized = text.strip()

    dates: set[str] = set()
    dates.update(m.group(0) for m in _YEAR_RE.finditer(normalized))
    dates.update(m.group(0).lower() for m in _DATE_NUMERIC_RE.finditer(normalized))
    dates.update(m.group(0).lower() for m in _MONTH_YEAR_RE.finditer(normalized))
    dates.update(m.group(0).lower() for m in _DATE_TEXT_RE.finditer(normalized))

    amounts: set[str] = set()
    for m in _AMOUNT_RE.finditer(normalized):
        cleaned = re.sub(r"\s+", "", m.group(0).lower())
        amounts.add(cleaned)

    periods: set[str] = set()
    for m in _PERIOD_RE.finditer(normalized):
        periods.add(" ".join(m.group(0).lower().split()))

    identifiers: set[str] = set()
    for m in _IDENTIFIER_RE.finditer(normalized):
        digits = re.sub(r"\D", "", m.group(0))
        if digits:
            identifiers.add(digits)

    return CriticalEntities(
        dates=frozenset(dates),
        amounts=frozenset(amounts),
        periods=frozenset(periods),
        identifiers=frozenset(identifiers),
    )
