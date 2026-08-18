"""Templates de code utilisés par le générateur pour créer un nouveau module
respectant la convention entities/application/infrastructure du projet.
"""
from __future__ import annotations


def entities_init_template(module_name: str) -> str:
    return f'"""Entités métier du module {module_name}. Zéro dépendance externe."""\n'


def application_init_template(module_name: str) -> str:
    return f'"""Logique applicative du module {module_name} (orchestration, ports)."""\n'


def infrastructure_init_template(module_name: str) -> str:
    return f'"""Implémentations concrètes (adapters) du module {module_name}."""\n'


def port_template(module_name: str, port_name: str) -> str:
    class_name = "".join(part.capitalize() for part in port_name.split("_"))
    return f'''"""Port abstrait du module {module_name} : {port_name}."""
from __future__ import annotations

from abc import ABC, abstractmethod


class {class_name}(ABC):
    """Interface à implémenter par les adapters concrets de ce port."""

    @abstractmethod
    async def execute(self, *args, **kwargs):
        raise NotImplementedError


class {class_name}UnavailableError(Exception):
    """Levée quand la dépendance externe de ce port est indisponible."""
'''


def entity_template(module_name: str, entity_name: str) -> str:
    class_name = "".join(part.capitalize() for part in entity_name.split("_"))
    return f'''"""Entité métier : {entity_name} du module {module_name}."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class {class_name}:
    """TODO: définir les champs de cette entité."""

    id: str
'''


def application_service_template(module_name: str, service_name: str) -> str:
    class_name = "".join(part.capitalize() for part in service_name.split("_"))
    return f'''"""Service applicatif : {service_name} du module {module_name}."""
from __future__ import annotations

import logging

logger = logging.getLogger("semantic_gateway.{module_name}")


class {class_name}:
    """TODO: décrire la responsabilité de ce service."""

    def __init__(self) -> None:
        pass
'''


def infrastructure_adapter_template(module_name: str, adapter_name: str) -> str:
    class_name = "".join(part.capitalize() for part in adapter_name.split("_"))
    return f'''"""Adapter concret : {adapter_name} du module {module_name}.

Toute erreur externe doit être convertie en exception du port correspondant,
avec try/except, timeout et retry si l'appel traverse le réseau.
"""
from __future__ import annotations


class {class_name}Adapter:
    """TODO: implémenter le port correspondant de ce module."""

    def __init__(self) -> None:
        pass
'''


def test_template(module_name: str) -> str:
    return f'''"""Tests unitaires du module {module_name}."""
from __future__ import annotations


def test_placeholder():
    """TODO: remplacer par de vrais tests dès que la logique métier existe."""
    assert True
'''
