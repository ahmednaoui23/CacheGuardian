"""Benchmark : mesure le taux de faux positifs évités par le garde-fou d'entités,
sur un jeu de paires de questions volontairement pièges (proches sémantiquement,
mais avec un détail qui change le sens réel).

Ce benchmark est la preuve chiffrée de la différenciation du projet : sans
entity_guard, un cache sémantique à seuil brut confondrait ces paires.
"""
from __future__ import annotations

from caching.application.entity_guard import extract_critical_entities

# Paires (question_originale, question_similaire_mais_differente,
#         description_du_piege)
TRAP_PAIRS: list[tuple[str, str, str]] = [
    (
        "Quel est le tarif en 2023 ?",
        "Quel est le tarif en 2024 ?",
        "année différente",
    ),
    (
        "Ma commande #4521 n'est jamais arrivée",
        "Ma commande #3872 n'est jamais arrivée",
        "numéro de commande différent",
    ),
    (
        "Le produit coûte combien, 150€ c'est ça ?",
        "Le produit coûte combien, 200€ c'est ça ?",
        "montant différent",
    ),
    (
        "Quel est le chiffre d'affaires ce trimestre ?",
        "Quel est le chiffre d'affaires le trimestre dernier ?",
        "période relative différente",
    ),
    (
        "J'ai payé 99,90€ le 12/03/2023, où est ma facture ?",
        "J'ai payé 99,90€ le 12/03/2024, où est ma facture ?",
        "date précise différente, montant identique",
    ),
]

# Paires qui DOIVENT être reconnues comme identiques (pas de faux négatif)
SAFE_PAIRS: list[tuple[str, str, str]] = [
    (
        "Quel est le tarif en 2023 ?",
        "Le tarif de 2023 est de combien ?",
        "reformulation, même année",
    ),
    (
        "Comment fonctionne le remboursement ?",
        "Quelle est la politique de remboursement ?",
        "reformulation, aucune entité critique",
    ),
    (
        "Ma commande #4521 est en retard",
        "Où en est ma commande #4521 ?",
        "reformulation, même identifiant",
    ),
]


def test_entity_guard_rejects_all_trap_pairs():
    """Sur chaque paire piège, le garde-fou doit détecter la différence
    d'entités critiques et donc empêcher un faux positif de cache.
    """
    false_positives = []

    for original, similar_but_different, trap_description in TRAP_PAIRS:
        entities_original = extract_critical_entities(original)
        entities_new = extract_critical_entities(similar_but_different)

        if entities_original.matches(entities_new):
            false_positives.append(trap_description)

    false_positive_rate = len(false_positives) / len(TRAP_PAIRS)

    print(f"\n--- Benchmark anti-faux-positifs ---")
    print(f"Paires testées : {len(TRAP_PAIRS)}")
    print(f"Faux positifs détectés : {len(false_positives)}")
    print(f"Taux de faux positifs : {false_positive_rate:.1%}")
    if false_positives:
        print(f"Pièges non détectés : {false_positives}")

    assert false_positive_rate == 0.0, (
        f"entity_guard a laissé passer {len(false_positives)} faux positifs : "
        f"{false_positives}"
    )


def test_entity_guard_does_not_over_reject_safe_pairs():
    """Sur les paires sûres (vraies reformulations), le garde-fou ne doit
    pas créer de faux négatifs (sur-rejet).
    """
    false_negatives = []

    for original, reformulation, description in SAFE_PAIRS:
        entities_original = extract_critical_entities(original)
        entities_reformulation = extract_critical_entities(reformulation)

        if not entities_original.matches(entities_reformulation):
            false_negatives.append(description)

    print(f"\n--- Benchmark faux négatifs ---")
    print(f"Paires sûres testées : {len(SAFE_PAIRS)}")
    print(f"Faux négatifs (sur-rejets) : {len(false_negatives)}")

    assert not false_negatives, (
        f"entity_guard a sur-rejeté {len(false_negatives)} paires sûres : "
        f"{false_negatives}"
    )
