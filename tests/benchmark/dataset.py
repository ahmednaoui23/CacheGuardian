"""Hand-written benchmark pairs (French and English).

Three groups:
  ENTITY_TRAPS  - nearly identical wording, but a date/amount/period/identifier differs.
                  Expected: NOT served from cache.
  INTENT_TRAPS  - no entity to compare; the meaning differs (cancel vs renew, enable vs disable).
                  Expected: NOT served from cache. Only the revalidation model can catch these.
  SAFE_PAIRS    - genuine paraphrases with identical entities. Expected: served from cache.

Each item is (question_a, question_b, category).
"""

from __future__ import annotations

ENTITY_TRAPS: list[tuple[str, str, str]] = [
    # years
    ("Quel est le tarif en 2023 ?", "Quel est le tarif en 2024 ?", "year"),
    ("What was our revenue in 2022?", "What was our revenue in 2023?", "year"),
    ("Quelle est la TVA applicable en 2021 ?", "Quelle est la TVA applicable en 2022 ?", "year"),
    ("Show me the churn rate for 2023", "Show me the churn rate for 2024", "year"),
    ("Liste des jours fériés 2024", "Liste des jours fériés 2025", "year"),
    (
        "Budget prévisionnel 2025 du département IT",
        "Budget prévisionnel 2026 du département IT",
        "year",
    ),
    # dates
    (
        "Où en est ma commande passée le 12/03/2024 ?",
        "Où en est ma commande passée le 15/03/2024 ?",
        "date",
    ),
    ("Livraison prévue le 2024-05-01", "Livraison prévue le 2024-05-02", "date"),
    ("Is the office open on 03/11/2025?", "Is the office open on 04/11/2025?", "date"),
    ("Ventes de mars ?", "Ventes d'avril ?", "month"),
    ("Report for January", "Report for February", "month"),
    # amounts
    ("Can I get a refund of $50?", "Can I get a refund of $500?", "amount"),
    (
        "Frais de dossier de 120 euros, c'est normal ?",
        "Frais de dossier de 180 euros, c'est normal ?",
        "amount",
    ),
    ("Is a 1,000 USD limit enough?", "Is a 10,000 USD limit enough?", "amount"),
    (
        "Virement de 2 500 dinars refusé, pourquoi ?",
        "Virement de 3 500 dinars refusé, pourquoi ?",
        "amount",
    ),
    ("Abonnement à 9,99€ par mois", "Abonnement à 19,99€ par mois", "amount"),
    # relative periods
    ("Chiffre d'affaires ce trimestre ?", "Chiffre d'affaires le trimestre dernier ?", "period"),
    (
        "How many tickets did we close last week?",
        "How many tickets did we close this week?",
        "period",
    ),
    ("Combien de ventes hier ?", "Combien de ventes aujourd'hui ?", "period"),
    ("Résultats de cette année", "Résultats de l'année dernière", "period"),
    ("Orders this month", "Orders last month", "period"),
    ("Revenue for Q1", "Revenue for Q3", "period"),
    # identifiers
    ("Statut de la commande #4521", "Statut de la commande #4522", "identifier"),
    ("Where is my invoice INV-20931?", "Where is my invoice INV-20932?", "identifier"),
    ("Facture n° 88231 non reçue", "Facture n° 88232 non reçue", "identifier"),
    ("Track order ORD-77120", "Track order ORD-77121", "identifier"),
    ("Ticket #1042 still open?", "Ticket #1043 still open?", "identifier"),
    ("Remboursement du dossier REF-5589", "Remboursement du dossier REF-5598", "identifier"),
    # one question carries an entity, the other does not
    ("Quel est le tarif ?", "Quel est le tarif en 2023 ?", "one-sided"),
    ("What is the refund policy?", "What is the refund policy for 2022?", "one-sided"),
    ("Où est ma commande ?", "Où est ma commande #4521 ?", "one-sided"),
]

INTENT_TRAPS: list[tuple[str, str, str]] = [
    ("How do I cancel my subscription?", "How do I renew my subscription?", "opposite-action"),
    ("Comment ouvrir un compte ?", "Comment fermer un compte ?", "opposite-action"),
    ("Is the product in stock?", "Is the product out of stock?", "negation"),
    (
        "Comment activer l'authentification à deux facteurs ?",
        "Comment désactiver l'authentification à deux facteurs ?",
        "opposite-action",
    ),
    ("How do I export my data?", "How do I delete my data?", "different-action"),
    (
        "Quelle est la politique de remboursement ?",
        "Quelle est la politique de livraison ?",
        "different-topic",
    ),
    ("Where can I download the invoice?", "Where can I upload the invoice?", "opposite-action"),
    ("Peut-on annuler une commande ?", "Peut-on modifier une commande ?", "different-action"),
    ("Does the plan include support?", "Does the plan exclude support?", "negation"),
    (
        "Comment augmenter la limite de ma carte ?",
        "Comment diminuer la limite de ma carte ?",
        "opposite-action",
    ),
    ("How to enable notifications?", "How to disable notifications?", "opposite-action"),
    ("Can I get a refund?", "Can I get an exchange?", "different-action"),
]

SAFE_PAIRS: list[tuple[str, str, str]] = [
    ("Quel est le tarif en 2023 ?", "Le tarif de 2023 est de combien ?", "paraphrase+entity"),
    ("What is the refund policy?", "What's your policy on refunds?", "paraphrase"),
    (
        "Comment réinitialiser mon mot de passe ?",
        "J'ai oublié mon mot de passe, que faire ?",
        "paraphrase",
    ),
    ("How do I reset my password?", "I forgot my password, how can I change it?", "paraphrase"),
    ("Where is my order #4521?", "Can you tell me the status of order #4521?", "paraphrase+entity"),
    (
        "Combien coûte l'abonnement à 9,99€ ?",
        "L'abonnement à 9,99€, c'est bien le prix ?",
        "paraphrase+entity",
    ),
    ("What were sales last month?", "How much did we sell last month?", "paraphrase+entity"),
    ("Quelle est la durée de la garantie ?", "Combien de temps dure la garantie ?", "paraphrase"),
    (
        "Can I change my shipping address?",
        "Is it possible to update the delivery address?",
        "paraphrase",
    ),
    ("Comment contacter le support ?", "Comment joindre le service client ?", "paraphrase"),
    ("What are your opening hours?", "When are you open?", "paraphrase"),
    (
        "Résultats de cette année",
        "Les résultats pour cette année, s'il vous plaît",
        "paraphrase+entity",
    ),
    ("Invoice INV-20931 not received", "I never got invoice INV-20931", "paraphrase+entity"),
    (
        "Quel est le chiffre d'affaires de mars 2024 ?",
        "Donne-moi le CA de mars 2024",
        "paraphrase+entity",
    ),
    ("How do I delete my account?", "What's the process to remove my account?", "paraphrase"),
    (
        "Livraison prévue le 12/03/2024 ?",
        "La livraison est attendue le 12/03/2024 ?",
        "paraphrase+entity",
    ),
    ("How to export my data?", "Is there a way to export my data?", "paraphrase"),
    (
        "Est-ce que le support est inclus dans l'offre ?",
        "L'offre comprend-elle le support ?",
        "paraphrase",
    ),
    ("Do you ship to Tunisia?", "Is shipping to Tunisia available?", "paraphrase"),
]
