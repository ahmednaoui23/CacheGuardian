"""Générateur de module : crée la structure entities/application/infrastructure
d'un nouveau module métier, cohérente avec les modules existants du projet
(caching, revalidation, llm_gateway, security, observability).

Usage:
    python -m tooling.generator.generate_module --name payment_validation
    python -m tooling.generator.generate_module --name payment_validation \\
        --entity invoice --port storage_port --service validation_service \\
        --adapter postgres_adapter

Sans options d'entité/port/service/adapter, seule la structure vide (avec
__init__.py) est créée -> à compléter ensuite manuellement ou via des appels
supplémentaires à ce même générateur.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from tooling.generator import templates

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def _write_file(path: Path, content: str, force: bool) -> None:
    if path.exists() and not force:
        print(f"  [SKIP] {path.relative_to(PROJECT_ROOT)} (déjà existant, utilisez --force)")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    print(f"  [OK]   {path.relative_to(PROJECT_ROOT)}")


def generate_module(
    name: str,
    entities: list[str] | None = None,
    ports: list[str] | None = None,
    services: list[str] | None = None,
    adapters: list[str] | None = None,
    force: bool = False,
) -> None:
    module_root = PROJECT_ROOT / name
    print(f"Génération du module '{name}' dans {module_root.relative_to(PROJECT_ROOT)}/\n")

    layers = ["entities", "application", "application/ports", "infrastructure"]
    for layer in layers:
        layer_path = module_root / layer
        layer_path.mkdir(parents=True, exist_ok=True)
        _write_file(layer_path / "__init__.py", "", force=True)

    _write_file(module_root / "__init__.py", "", force=True)
    _write_file(
        module_root / "entities" / "__init__.py",
        templates.entities_init_template(name),
        force=True,
    )
    _write_file(
        module_root / "application" / "__init__.py",
        templates.application_init_template(name),
        force=True,
    )
    _write_file(
        module_root / "infrastructure" / "__init__.py",
        templates.infrastructure_init_template(name),
        force=True,
    )

    for entity_name in entities or []:
        _write_file(
            module_root / "entities" / f"{entity_name}.py",
            templates.entity_template(name, entity_name),
            force,
        )

    for port_name in ports or []:
        _write_file(
            module_root / "application" / "ports" / f"{port_name}.py",
            templates.port_template(name, port_name),
            force,
        )

    for service_name in services or []:
        _write_file(
            module_root / "application" / f"{service_name}.py",
            templates.application_service_template(name, service_name),
            force,
        )

    for adapter_name in adapters or []:
        _write_file(
            module_root / "infrastructure" / f"{adapter_name}.py",
            templates.infrastructure_adapter_template(name, adapter_name),
            force,
        )

    test_dir = PROJECT_ROOT / "tests" / "unit"
    test_dir.mkdir(parents=True, exist_ok=True)
    _write_file(test_dir / f"test_{name}.py", templates.test_template(name), force)

    print(f"\nModule '{name}' généré. Prochaine étape : implémenter la logique "
          f"dans application/, puis les tests dans tests/unit/test_{name}.py")


def main() -> None:
    parser = argparse.ArgumentParser(description="Génère un nouveau module hexagonal.")
    parser.add_argument("--name", required=True, help="Nom du module (snake_case)")
    parser.add_argument("--entity", action="append", dest="entities", default=[])
    parser.add_argument("--port", action="append", dest="ports", default=[])
    parser.add_argument("--service", action="append", dest="services", default=[])
    parser.add_argument("--adapter", action="append", dest="adapters", default=[])
    parser.add_argument(
        "--force", action="store_true", help="Écrase les fichiers déjà existants"
    )
    args = parser.parse_args()

    if not args.name.isidentifier():
        print(f"Erreur: '{args.name}' n'est pas un nom de module Python valide.")
        sys.exit(1)

    generate_module(
        name=args.name,
        entities=args.entities,
        ports=args.ports,
        services=args.services,
        adapters=args.adapters,
        force=args.force,
    )


if __name__ == "__main__":
    main()
