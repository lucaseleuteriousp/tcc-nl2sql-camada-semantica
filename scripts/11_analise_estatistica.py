#!/usr/bin/env python3
"""Análise estatística do efeito da camada semântica.

O relatório (`03_relatorio.py`) descreve os dados; este script testa se a
diferença entre os cenários é maior do que a variação entre repetições.

**Método: teste de permutação pareado.** O pareamento é por pergunta. Para cada uma, as seis execuções
(três de cada cenário) são reembaralhadas e reatribuídas aos cenários; a
estatística é a média, entre perguntas, da diferença de taxa de sucesso. Sob a
hipótese nula os dois cenários são intercambiáveis, e a distribuição obtida é a
referência do teste. Ele indica se a diferença nas perguntas avaliadas é maior do
que a variação entre repetições; não mede se o ganho se repetiria em outras
perguntas.

O intervalo de confiança sai da **mesma** distribuição nula, e não de uma
aproximação normal: a nula aqui é discreta — as taxas só assumem múltiplos de
1/3, e a média múltiplos de 1/585 —, e misturar as duas abordagens produziria um
intervalo e um p-valor mutuamente inconsistentes.

Uso:
    python scripts/11_analise_estatistica.py
    python scripts/11_analise_estatistica.py --reamostragens 100000
"""

from __future__ import annotations

import argparse
import collections
import json
import random
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import PERGUNTAS, RESULTADOS  # noqa: E402

SEMENTE = 7


def carregar(caminho: Path):
    """Indexa as execuções por pergunta e cenário."""
    por_pergunta = collections.defaultdict(lambda: collections.defaultdict(list))
    with open(caminho, encoding="utf-8") as f:
        for linha in f:
            if not linha.strip():
                continue
            r = json.loads(linha)
            if r.get("acerto") is not None:
                por_pergunta[r["question_id"]][r["cenario"]].append(r["acerto"])
    return por_pergunta


def diferenca_observada(por_pergunta, ids) -> float:
    """Média, entre perguntas, da diferença de taxa de sucesso (T1 − T0)."""
    difs = []
    for q in ids:
        d = por_pergunta[q]
        difs.append(sum(d["T1"]) / len(d["T1"]) - sum(d["T0"]) / len(d["T0"]))
    return statistics.mean(difs)


def testar(por_pergunta, ids, reamostragens: int, semente: int = SEMENTE) -> dict:
    """Teste de permutação pareado, com intervalo de confiança pela mesma nula."""
    k = len(por_pergunta[ids[0]]["T0"])
    agrupado = {q: por_pergunta[q]["T0"] + por_pergunta[q]["T1"] for q in ids}

    observado = diferenca_observada(por_pergunta, ids)

    rnd = random.Random(semente)
    nulos = []
    for _ in range(reamostragens):
        difs = []
        for q in ids:
            v = agrupado[q][:]
            rnd.shuffle(v)
            difs.append(sum(v[k:]) / k - sum(v[:k]) / k)
        nulos.append(statistics.mean(difs))

    nulos.sort()
    # A folga evita perder empates por arredondamento de ponto flutuante.
    extremos = sum(1 for x in nulos if abs(x) >= abs(observado) - 1e-9)
    p = extremos / len(nulos)

    # Intervalo pela mesma distribuição: o efeito observado deslocado pelos
    # percentis da nula. Usar 1,96·desvio-padrão daria um intervalo mais estreito
    # que o p-valor implica, porque a nula não é normal.
    q_inf = nulos[int(0.025 * len(nulos))]
    q_sup = nulos[int(0.975 * len(nulos))]
    # O intervalo bilateral do efeito é [obs − q_sup, obs − q_inf]: inverter o
    # sinal é o que desloca os quantis da nula para a escala do observado.
    ic = (observado - q_sup, observado - q_inf)

    return {
        "n_perguntas": len(ids),
        "observado": observado,
        "p": p,
        "ic": ic,
        "valores_distintos": len({round(x, 12) for x in nulos}),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arquivo", nargs="?", help="JSONL classificado")
    parser.add_argument("--reamostragens", type=int, default=20000)
    args = parser.parse_args()

    if args.arquivo:
        entrada = Path(args.arquivo)
    else:
        candidatos = sorted(
            RESULTADOS.glob("*_classificado.jsonl"), key=lambda p: p.stat().st_mtime
        )
        if not candidatos:
            print("Nenhum resultado classificado.")
            return 1
        entrada = candidatos[-1]

    por_pergunta = carregar(entrada)
    ids = sorted(por_pergunta)
    piloto = {
        p["question_id"]
        for p in json.loads((PERGUNTAS / "piloto_30.json").read_text(encoding="utf-8"))
    }

    recortes = [
        ("Todas as perguntas", ids),
        ("As 31 do piloto", [q for q in ids if q in piloto]),
        ("As demais", [q for q in ids if q not in piloto]),
    ]

    print("=" * 76)
    print("ANÁLISE ESTATÍSTICA — efeito da camada semântica")
    print("=" * 76)
    print(f"\nArquivo: {entrada.name}")
    print(f"Permutações por recorte: {args.reamostragens:,}")
    print(f"\nUnidade: taxa de sucesso da pergunta, agregando as repetições.")
    print("Hipótese nula: os dois cenários são intercambiáveis dentro da pergunta.\n")
    print(f"  {'Recorte':22} {'perg':>5} {'efeito':>9} {'IC 95%':>20} {'p':>7}")
    print("  " + "-" * 68)

    for rotulo, recorte in recortes:
        r = testar(por_pergunta, recorte, args.reamostragens)
        efeito = r["observado"] * 100
        ic = (r["ic"][0] * 100, r["ic"][1] * 100)
        print(
            f"  {rotulo:22} {r['n_perguntas']:>5} {efeito:>+8.1f}pp "
            f"({ic[0]:>+6.1f};{ic[1]:>+6.1f}) {r['p']:>7.3f}"
        )

    print()
    print("  Nota: a distribuição nula é discreta, o que torna o p-valor")
    print("  conservador em relação a uma aproximação normal. O intervalo sai")
    print("  da mesma distribuição, para que p e IC sejam coerentes.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
