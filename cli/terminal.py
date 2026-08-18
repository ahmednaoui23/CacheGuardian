"""CLI simple pour tester le gateway sans interface graphique.

Usage:
    python -m cli.terminal
"""
from __future__ import annotations

import asyncio

import httpx


async def main() -> None:
    base_url = "http://localhost:8000"
    api_key = input("Clé API (X-API-Key): ").strip()

    print("Semantic Gateway - CLI de démo. Tapez 'exit' pour quitter.\n")

    async with httpx.AsyncClient(base_url=base_url, headers={"X-API-Key": api_key}) as client:
        while True:
            question = input("Question > ").strip()
            if question.lower() in {"exit", "quit"}:
                break
            if not question:
                continue

            try:
                response = await client.post("/ask", json={"question": question}, timeout=30.0)
                response.raise_for_status()
                data = response.json()
                hit_label = "CACHE HIT" if data["cache_hit"] else "LLM CALL"
                print(f"\n[{hit_label}] ({data['decision']}, {data['latency_ms']}ms)")
                if data.get("similarity_score") is not None:
                    print(f"  similarity: {data['similarity_score']:.3f}")
                if data.get("revalidation_score") is not None:
                    print(f"  revalidation confidence: {data['revalidation_score']:.3f}")
                print(f"\n{data['answer']}\n")
            except httpx.HTTPStatusError as exc:
                print(f"Error {exc.response.status_code}: {exc.response.text}\n")
            except httpx.RequestError as exc:
                print(f"Connection error: {exc}\n")


if __name__ == "__main__":
    asyncio.run(main())
