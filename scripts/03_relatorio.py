#!/usr/bin/env python3
"""Relatório de resultados.

Consolida os registros JSONL em acurácia, alucinação e custo, por cenário, por
estrato de dificuldade e em comparação pareada por pergunta.

Uso:
    python scripts/03_relatorio.py                          # arquivo mais recente
    python scripts/03_relatorio.py experiments/resultados/x.jsonl
    python scripts/03_relatorio.py --json                   # saída em JSON
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import RESULTADOS  # noqa: E402
from src.avaliacao.metricas import (  # noqa: E402
    agregar,
    carregar_registros,
    comparacao_pareada,
    modelos_sem_preco,
    por_dificuldade,
    taxa_media_por_cenario,
)

# Rótulos do pareamento. Os nomes das chaves vêm da primeira versão da análise,
# quando a comparação era binária; com repetições, o que se compara é a taxa de
# sucesso da pergunta em cada cenário, e o rótulo precisa dizer isso.
ROTULOS_PAREADO = {
    "T0_errou_T1_acertou": "T1 com taxa maior",
    "T0_acertou_T1_errou": "T0 com taxa maior",
    "ambos_acertaram": "ambos 100%",
    "ambos_erraram": "ambos 0%",
    "empate": "empate parcial",
}


def arquivo_mais_recente() -> Path:
    """Localiza o JSONL mais recente em experiments/resultados/."""
    arquivos = sorted(RESULTADOS.glob("*.jsonl"), key=lambda p: p.stat().st_mtime)
    if not arquivos:
        raise FileNotFoundError(
            f"Nenhum resultado em {RESULTADOS}. Rode o agente primeiro."
        )
    return arquivos[-1]


def imprimir_tabela(cenarios: dict) -> None:
    print("\n" + "=" * 78)
    print("RESULTADO POR CENÁRIO")
    print("=" * 78)

    cabecalho = (
        f"{'Cenário':<8} {'N':>4} {'EX':>8} {'CR':>7} {'IR':>7} {'ER':>7} "
        f"{'Tokens':>9} {'Iter':>6} {'Lat(ms)':>9} {'US$':>10}"
    )
    print(cabecalho)
    print("-" * 78)

    for cenario, r in sorted(cenarios.items()):
        print(
            f"{cenario:<8} {r.n_executadas:>4} {r.ex:>8.3f} {r.cr:>7.3f} "
            f"{r.ir:>7.3f} {r.er:>7.3f} {r.custo.tokens_totais():>9,} "
            f"{r.custo.iteracoes:>6.2f} {r.custo.latencia_ms_media:>9,.0f} "
            f"{r.custo.custo_usd:>10.4f}"
        )

    print("\nEX = Execution Accuracy | CR+IR+ER = 1 | IR = alucinação (SQL válido, resultado errado)")

    for cenario, r in sorted(cenarios.items()):
        if r.descartadas:
            print(f"  {cenario}: {r.descartadas} execução(ões) descartada(s) por falha de provedor")


def avisar_modelos_sem_preco(registros: list) -> None:
    """Avisa quando há modelo fora da tabela de preços.

    Sem o aviso, o custo zerado passaria por custo zero legítimo — o erro mais
    fácil de cometer ao ler o relatório, e o mais caro de não perceber, porque
    invalida a dimensão de custo do trabalho.
    """
    desconhecidos = modelos_sem_preco(registros)
    if desconhecidos:
        print("\n" + "!" * 78)
        print("ATENÇÃO: modelo(s) fora da tabela de preços — o custo está zerado.")
        for modelo in desconhecidos:
            print(f"  - {modelo}")
        print("  Atualize PRECOS em src/avaliacao/metricas.py antes de reportar custo.")
        print("!" * 78)


def imprimir_pareado(transicoes: dict, taxas: dict) -> None:
    print("\n" + "=" * 78)
    print("COMPARAÇÃO PAREADA POR PERGUNTA")
    print("=" * 78)
    print("  unidade: taxa de sucesso da pergunta, agregando as repetições")
    total = sum(v for k, v in transicoes.items() if k != "incompleto")
    for chave, valor in transicoes.items():
        if chave == "incompleto":
            continue
        pct = (valor / total * 100) if total else 0.0
        rotulo = ROTULOS_PAREADO.get(chave, chave.replace("_", " "))
        print(f"  {rotulo:<26} {valor:>4}  ({pct:>5.1f}%)")
    if transicoes.get("incompleto"):
        print(f"  {'perguntas incompletas':<26} {transicoes['incompleto']:>4}")

    ganho = transicoes.get("T0_errou_T1_acertou", 0)
    perda = transicoes.get("T0_acertou_T1_errou", 0)
    liquido = ganho - perda
    sinal = "+" if liquido >= 0 else ""
    print(f"\n  Efeito líquido do T1: {sinal}{liquido} pergunta(s) "
          f"({ganho} ganhas, {perda} perdidas)")

    if taxas:
        t0 = taxas.get("T0", 0.0)
        t1 = taxas.get("T1", 0.0)
        print(f"  Taxa média por pergunta:  T0 {t0:>5.1%}   T1 {t1:>5.1%}   "
              f"delta {t1 - t0:+.1%}")


def imprimir_por_dificuldade(estratos: dict) -> None:
    print("\n" + "=" * 78)
    print("POR ESTRATO DE DIFICULDADE")
    print("=" * 78)
    print(f"{'Dificuldade':<14} {'Cenário':<8} {'N':>4} {'EX':>8} {'IR':>7} {'Tokens':>9}")
    print("-" * 78)
    for dificuldade, cenarios in estratos.items():
        for cenario, r in sorted(cenarios.items()):
            print(
                f"{dificuldade:<14} {cenario:<8} {r.n_executadas:>4} "
                f"{r.ex:>8.3f} {r.ir:>7.3f} {r.custo.tokens_totais():>9,}"
            )


def imprimir_erros(cenarios: dict) -> None:
    tem_erro = any(r.distribuicao_erros for r in cenarios.values())
    if not tem_erro:
        print("\n  (sem categorias de erro registradas — classificação qualitativa pendente)")
        return
    print("\n" + "=" * 78)
    print("DISTRIBUIÇÃO DOS ERROS SEMÂNTICOS (casos de IR)")
    print("=" * 78)
    for cenario, r in sorted(cenarios.items()):
        if not r.distribuicao_erros:
            continue
        print(f"  {cenario}:")
        for categoria, contagem in sorted(
            r.distribuicao_erros.items(), key=lambda kv: -kv[1]
        ):
            print(f"    {categoria:<26} {contagem:>4}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arquivo", nargs="?", help="JSONL de resultados")
    parser.add_argument("--json", action="store_true", help="saída em JSON")
    args = parser.parse_args()

    caminho = Path(args.arquivo) if args.arquivo else arquivo_mais_recente()
    registros = carregar_registros([caminho])

    cenarios = {c: agregar(registros, c) for c in sorted({r.get("cenario") for r in registros})}
    transicoes = comparacao_pareada(registros)
    taxas = taxa_media_por_cenario(registros)
    estratos = por_dificuldade(registros)

    if args.json:
        saida = {
            "arquivo": str(caminho),
            "total_execucoes": len(registros),
            "por_cenario": {c: r.para_dicionario() for c, r in cenarios.items()},
            "pareado": transicoes,
            "taxa_media_por_pergunta": taxas,
            "por_dificuldade": {
                d: {c: r.para_dicionario() for c, r in cs.items()}
                for d, cs in estratos.items()
            },
        }
        print(json.dumps(saida, ensure_ascii=False, indent=2))
        return 0

    print("=" * 78)
    print(f"RELATÓRIO — {caminho.name}")
    print(f"Total de execuções: {len(registros)}")
    print("=" * 78)

    imprimir_tabela(cenarios)
    imprimir_pareado(transicoes, taxas)
    imprimir_por_dificuldade(estratos)
    imprimir_erros(cenarios)
    avisar_modelos_sem_preco(registros)

    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
