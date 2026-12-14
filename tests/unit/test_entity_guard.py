"""Tests unitaires de entity_guard : le cœur différenciant du projet.

Aucune dépendance externe (pas de réseau, pas de modèle ML) -> rapides et
déterministes, exécutables en CI à chaque commit.
"""

from __future__ import annotations

from caching.application.entity_guard import extract_critical_entities


class TestYearExtraction:
    def test_extracts_single_year(self):
        entities = extract_critical_entities("Quel est le tarif en 2023 ?")
        assert "2023" in entities.dates

    def test_different_years_produce_different_entities(self):
        e1 = extract_critical_entities("Quel est le tarif en 2023 ?")
        e2 = extract_critical_entities("Quel est le tarif en 2024 ?")
        assert not e1.matches(e2)

    def test_same_year_produces_matching_entities(self):
        e1 = extract_critical_entities("Quel est le tarif en 2023 ?")
        e2 = extract_critical_entities("Le tarif de 2023 est de combien ?")
        assert e1.matches(e2)


class TestAmountExtraction:
    def test_extracts_euro_amount(self):
        entities = extract_critical_entities("Le produit coûte 150€")
        assert len(entities.amounts) == 1

    def test_different_amounts_do_not_match(self):
        e1 = extract_critical_entities("Le produit coûte 150€")
        e2 = extract_critical_entities("Le produit coûte 200€")
        assert not e1.matches(e2)

    def test_same_amount_matches(self):
        e1 = extract_critical_entities("Le produit coûte 150€")
        e2 = extract_critical_entities("150€ pour le produit, c'est correct ?")
        assert e1.matches(e2)


class TestRelativePeriods:
    def test_extracts_relative_period(self):
        entities = extract_critical_entities("Quel est le chiffre ce trimestre ?")
        assert "ce trimestre" in entities.periods

    def test_different_periods_do_not_match(self):
        e1 = extract_critical_entities("Le chiffre ce trimestre ?")
        e2 = extract_critical_entities("Le chiffre le trimestre dernier ?")
        assert not e1.matches(e2)


class TestIdentifierExtraction:
    def test_extracts_order_number(self):
        entities = extract_critical_entities("Ma commande #4521 n'est pas arrivée")
        assert "4521" in entities.identifiers

    def test_different_order_numbers_do_not_match(self):
        e1 = extract_critical_entities("Ma commande #4521 n'est pas arrivée")
        e2 = extract_critical_entities("Ma commande #3872 n'est pas arrivée")
        assert not e1.matches(e2)


class TestNoEntities:
    def test_question_without_entities_returns_empty(self):
        entities = extract_critical_entities("Comment fonctionne le remboursement ?")
        assert entities.is_empty()

    def test_two_questions_without_entities_match(self):
        e1 = extract_critical_entities("Comment fonctionne le remboursement ?")
        e2 = extract_critical_entities("Quelle est la politique de remboursement ?")
        assert e1.matches(e2)


class TestEdgeCases:
    def test_empty_string_returns_empty_entities(self):
        entities = extract_critical_entities("")
        assert entities.is_empty()

    def test_whitespace_only_returns_empty_entities(self):
        entities = extract_critical_entities("   ")
        assert entities.is_empty()

    def test_multiple_entities_in_same_question(self):
        entities = extract_critical_entities(
            "Ma commande #4521 de 150€ passée en 2023 n'est pas arrivée"
        )
        assert "4521" in entities.identifiers
        assert "2023" in entities.dates
        assert len(entities.amounts) == 1


class TestRealWorldFalsePositiveScenario:
    """Le scénario emblématique qui justifie ce module : deux questions
    quasi identiques textuellement mais avec un détail qui change tout.
    """

    def test_price_query_one_year_apart_does_not_match(self):
        old_question = extract_critical_entities("Quel est le tarif en 2023 ?")
        new_question = extract_critical_entities("Quel est le tarif ?")
        # La nouvelle question n'a pas d'année -> pas assez d'info pour
        # garantir la correspondance -> pas de match (politique conservatrice)
        assert not old_question.matches(new_question)
