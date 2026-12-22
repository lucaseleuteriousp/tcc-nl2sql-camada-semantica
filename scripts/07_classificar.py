#!/usr/bin/env python3
"""Classifica os erros de alinhamento semântico das execuções gravadas.

Lê o JSONL de resultados, atribui `categoria_erro` às consultas classificadas
como incorretas e grava um novo JSONL com o campo preenchido. A base de entrada
não é alterada: o registro bruto permanece como foi coletado, e a classificação
é uma camada derivada — o que permite reclassificar sem recolher.

A classificação é determinística (ver `src/avaliacao/classificador.py`), mas o
resultado não passou por um segundo avaliador. `--detalhar` mostra o que divergiu em
cada caso.

Uso:
    # classifica o resultado mais recente
    python scripts/07_classificar.py

    # arquivo específico, com explicação das divergências
    python scripts/07_classificar.py --arquivo experiments/resultados/execucao_X.jsonl --detalhar

    # auditar só os casos que a regra não resolveu
    python scripts/07_classificar.py --apenas-indeterminadas
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import RESULTADOS  # noqa: E402
from src.avaliacao.classificador import (  # noqa: E402
    CATEGORIA_INDETERMINADA,
    classificar,
    detalhar,
)


def arquivo_mais_recente() -> Path:
    arquivos = sorted(RESULTADOS.glob("*.jsonl"), key=lambda p: p.stat().st_mtime)
    if not arquivos:
        raise FileNotFoundError(
            f"Nenhum resultado em {RESULTADOS}. Rode o agente primeiro."
        )
    # O próprio script gera arquivos com sufixo; não classificá-los de novo
    # evita encadear `_classificado_classificado`.
    originais = [a for a in arquivos if "_classificado" not in a.stem]
    return (originais or arquivos)[-1]


def caminho_saida(entrada: Path) -> Path:
    return entrada.with_name(f"{entrada.stem}_classificado{entrada.suffix}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arquivo", nargs="?", help="JSONL de resultados")
    parser.add_argument("--saida", default=None, help="JSONL de saída")
    parser.add_argument(
        "--detalhar", action="store_true", help="mostra o que divergiu em cada caso"
    )
    parser.add_argument(
        "--apenas-indeterminadas",
        action="store_true",
        help="detalha somente os casos que a regra não resolveu",
    )
    parser.add_argument("--limite", type=int, default=10, help="máximo de casos detalhados")
    args = parser.parse_args()

    entrada = Path(args.arquivo) if args.arquivo else arquivo_mais_recente()
    saida = Path(args.saida) if args.saida else caminho_saida(entrada)

    registros = [
        json.loads(linha)
        for linha in entrada.read_text(encoding="utf-8").splitlines()
        if linha.strip()
    ]

    contagem = collections.Counter()
    por_cenario = collections.defaultdict(collections.Counter)
    exemplos = []

    for r in registros:
        # Só as consultas incorretas recebem categoria. As corretas não têm
        # desvio a classificar, e as com erro de execução não chegaram a
        # produzir resultado — a taxonomia descreve o alinhamento semântico.
        if r.get("acerto") is not False:
            continue

        gerado, gabarito = r.get("sql_gerado") or "", r.get("sql_gabarito") or ""
        categoria = classificar(gerado, gabarito)

        r["categoria_erro"] = categoria
        r["categoria_origem"] = "automatica"
        contagem[categoria] += 1
        por_cenario[r.get("cenario")][categoria] += 1

        if categoria == CATEGORIA_INDETERMINADA:
            exemplos.append(r)

    saida.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in registros) + "\n",
        encoding="utf-8",
    )

    total = sum(contagem.values())
    print("=" * 74)
    print(f"CLASSIFICAÇÃO — {entrada.name}")
    print(f"Consultas incorretas classificadas: {total}")
    print("=" * 74)

    if not total:
        print("\nNenhuma consulta incorreta nos registros.")
    else:
        print(f"\n  {'categoria':26} {'n':>5} {'%':>7}")
        print("  " + "-" * 42)
        for categoria, n in contagem.most_common():
            print(f"  {categoria:26} {n:>5} {100 * n / total:>6.1f}%")

        cenarios = sorted(por_cenario)
        if len(cenarios) > 1:
            print(f"\n  {'categoria':26} " + " ".join(f"{c:>6}" for c in cenarios))
            print("  " + "-" * (28 + 7 * len(cenarios)))
            for categoria, _ in contagem.most_common():
                linha = " ".join(f"{por_cenario[c][categoria]:>6}" for c in cenarios)
                print(f"  {categoria:26} {linha}")

    if exemplos:
        print(
            f"\n  {len(exemplos)} caso(s) sem diferença estrutural detectada "
            f"({100 * len(exemplos) / total:.1f}%) — auditar manualmente."
        )

    if args.detalhar:
        alvos = exemplos if args.apenas_indeterminadas else [
            r for r in registros if r.get("categoria_erro")
        ]
        print("\n" + "=" * 74)
        print("DIVERGÊNCIAS")
        print("=" * 74)
        for r in alvos[: args.limite]:
            d = detalhar(r.get("sql_gerado") or "", r.get("sql_gabarito") or "")
            print(
                f"\nq{r.get('question_id')} {r.get('cenario')} rep{r.get('repeticao')}"
                f"  ->  {d['categoria']}"
            )
            for dimensao, diff in d.get("divergencias", {}).items():
                faltando = diff["faltando_no_gerado"][:3]
                sobrando = diff["sobrando_no_gerado"][:3]
                if faltando:
                    print(f"    {dimensao} faltando : {faltando}")
                if sobrando:
                    print(f"    {dimensao} sobrando : {sobrando}")

    print(f"\nGravado em: {saida}")
    print(f"Relatório:  python scripts/03_relatorio.py {saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
