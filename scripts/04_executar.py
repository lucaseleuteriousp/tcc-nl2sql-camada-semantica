#!/usr/bin/env python3
"""Executa a bateria de perguntas nos dois cenários.

O custo por chamada de modelo é o principal recurso consumido pelo experimento.
Por isso o script exige confirmação explícita antes de iniciar, e imprime a
estimativa de chamadas que será feita.

Uso:
    # estimativa, sem executar
    python scripts/04_executar.py --dry-run

    # execução de fumaça: 3 perguntas, 1 cenário
    python scripts/04_executar.py --max-perguntas 3 --cenarios T0

    # bateria inteira, 3 repetições por pergunta
    python scripts/04_executar.py --repeticoes 3 --sim
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import LLM_MODEL, MAX_ITERACOES, PERGUNTAS  # noqa: E402
from src.agente.registro import GravadorResultados  # noqa: E402
from src.agente.runner import carregar_bateria, executar_bateria  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bateria", default=str(PERGUNTAS / "completa_195.json"))
    parser.add_argument("--cenarios", nargs="+", default=["T0", "T1"])
    parser.add_argument("--max-perguntas", type=int, default=None)
    parser.add_argument("--repeticoes", type=int, default=1)
    parser.add_argument("--max-iteracoes", type=int, default=MAX_ITERACOES)
    parser.add_argument("--saida", default=None, help="caminho do JSONL de saída")
    parser.add_argument("--dry-run", action="store_true", help="só estima, não executa")
    parser.add_argument("--sim", action="store_true", help="pula a confirmação")
    args = parser.parse_args()

    perguntas = carregar_bateria(Path(args.bateria))
    if args.max_perguntas:
        perguntas = perguntas[: args.max_perguntas]

    n_chamadas_max = len(perguntas) * len(args.cenarios) * args.repeticoes * args.max_iteracoes
    n_chamadas_min = len(perguntas) * len(args.cenarios) * args.repeticoes

    print("=" * 68)
    print("EXECUÇÃO DO EXPERIMENTO")
    print("=" * 68)
    print(f"  Bateria:        {args.bateria}")
    print(f"  Perguntas:      {len(perguntas)}")
    print(f"  Cenários:       {', '.join(args.cenarios)}")
    print(f"  Repetições:     {args.repeticoes}")
    print(f"  Modelo:         {LLM_MODEL}")
    print(f"  Máx. iterações: {args.max_iteracoes}")
    print(f"  Execuções:      {len(perguntas) * len(args.cenarios) * args.repeticoes}")
    print(f"  Chamadas ao modelo: entre {n_chamadas_min} e {n_chamadas_max}")
    print("=" * 68)

    if args.dry_run:
        print("\n--dry-run: nada foi executado.")
        return 0

    if not args.sim:
        resposta = input("\nConfirma a execução? [s/N] ").strip().lower()
        if resposta not in ("s", "sim", "y"):
            print("Cancelado.")
            return 1

    gravador = GravadorResultados(Path(args.saida) if args.saida else None)
    print(f"\nGravando em: {gravador.caminho}\n")

    for repeticao in range(1, args.repeticoes + 1):
        if args.repeticoes > 1:
            print(f"\n--- Repetição {repeticao}/{args.repeticoes} ---\n")
        executar_bateria(
            perguntas=perguntas,
            cenarios=args.cenarios,
            gravador=gravador,
            repeticao=repeticao,
            max_iteracoes=args.max_iteracoes,
        )

    print("\n" + "=" * 68)
    print(f"Concluído. Resultados em:\n  {gravador.caminho}")
    print(f"\nRelatório:\n  python scripts/03_relatorio.py {gravador.caminho}")
    print("=" * 68)
    return 0


if __name__ == "__main__":
    sys.exit(main())
