#!/usr/bin/env python3
"""Prepara o material de auditoria do gabarito do BIRD.

A justificativa é o ruído documentado do benchmark: Wretblad et al. (2024) medem
até 49% de pontos com erro no domínio `financial`. No trabalho foi feita só a
triagem automática; a revisão manual não foi realizada.

Auditar 195 consultas à mão é caro, e o avaliador precisa saber onde olhar. Este
script faz uma **triagem automática** que ordena os casos por suspeita, para que
a revisão humana comece pelo que tem mais chance de estar errado:

1. **Consulta de referência não executa** — sinal forte: o gabarito não roda.
2. **Não devolve nenhuma linha** — pode ser legítimo (pergunta sobre algo
   inexistente), mas é suspeito.
3. **Literal que não existe na coluna comparada** — o sinal mais forte. Exemplo: o
   modelo escreveu `'North Bohemia'` e a base só tem
   `'north Bohemia'`. Quando o literal do *gabarito* não casa nenhuma linha, é
   evidência de que a referência não corresponde aos dados.

Nenhum desses sinais prova erro — todos exigem julgamento humano. A triagem
existe para tornar a revisão viável, não para substituí-la.

Uso:
    python scripts/09_auditoria_gabarito.py
    python scripts/09_auditoria_gabarito.py --dominio financial
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import sqlglot  # noqa: E402
from sqlglot import exp  # noqa: E402

from config.settings import DOMINIOS, PERGUNTAS, RESULTADOS  # noqa: E402
from src.agente.ferramentas.sql import ExecutorSQL  # noqa: E402

AUDITORIA = RESULTADOS.parent / "auditoria"

INSTRUCOES = """\
# Auditoria do gabarito do BIRD

Material para revisão manual das consultas de referência.

## Como usar

Os casos estão ordenados por **suspeita**, do maior para o menor. Os sinais
levantados automaticamente estão listados em cada caso. Nenhum deles prova erro:
a pergunta pode legitimamente ter resposta vazia, e um literal ausente pode ser
intencional. O julgamento é humano.

Para cada caso, decida se a consulta de referência responde corretamente à
pergunta. Preencha a linha `Veredito:` com uma das formas:

    **Veredito:** CORRETO
    **Veredito:** SUSPEITO: <o que parece errado>
    **Veredito:** EXCLUIR: <justificativa>

## Sinais levantados

| Sinal | O que indica |
|---|---|
| `nao_executa` | A consulta de referência falha ao rodar — o gabarito não funciona |
| `zero_linhas` | Executa mas não devolve linha alguma |
| `literal_ausente` | Um valor literal do filtro não existe na coluna comparada |

---

"""

VEREDITO = "**Veredito:**"


def literais_com_coluna(sql: str) -> list:
    """Extrai os literais de texto comparados a colunas, com a coluna e a tabela.

    Interessa só a comparação direta `coluna = 'valor'`: é nela que a divergência
    entre o que a pergunta diz e o que a base guarda aparece. Literais em outras
    posições (dentro de função, em `IN`, em comparação entre colunas) ficam de
    fora para não gerar alarme falso.
    """
    try:
        arvore = sqlglot.parse_one(sql, dialect="sqlite")
    except Exception:  # noqa: BLE001
        return []

    # O nome que aparece na consulta é o alias (`T2`), não a tabela (`district`).
    # Sem resolver, o COUNT consultaria uma tabela inexistente, a consulta
    # falharia, e o sinal nunca dispararia — falha silenciosa, que é como este
    # defeito passou na primeira versão.
    aliases = {}
    for tabela in arvore.find_all(exp.Table):
        if tabela.name and tabela.alias:
            aliases[tabela.alias.lower()] = tabela.name.lower()

    achados = []
    for igualdade in arvore.find_all(exp.EQ):
        for coluna, literal in (
            (igualdade.this, igualdade.expression),
            (igualdade.expression, igualdade.this),
        ):
            if isinstance(coluna, exp.Column) and isinstance(literal, exp.Literal):
                if literal.is_string and coluna.name:
                    referencia = (coluna.table or "").lower()
                    achados.append(
                        (coluna.name, aliases.get(referencia, referencia), str(literal.this))
                    )
    return achados


def triagem(pergunta: dict, dominio: str) -> dict:
    """Roda os sinais automáticos sobre uma pergunta."""
    sinais = []
    linhas = None
    sql = pergunta.get("sql_gabarito") or ""

    with ExecutorSQL(dominio) as executor:
        resultado = executor.executar(sql)
        if not resultado.sucesso:
            sinais.append(("nao_executa", resultado.erro or ""))
            return {"sinais": sinais, "linhas": None}

        linhas = len(resultado.linhas)
        if linhas == 0:
            sinais.append(("zero_linhas", "a referencia nao devolve nenhuma linha"))

        # Um literal do gabarito que não casa nenhuma linha é o sinal mais forte:
        # significa que a referência filtra por um valor que não está na base.
        for coluna, tabela, valor in literais_com_coluna(sql):
            if not tabela:
                continue
            # O valor vem do próprio gabarito e o banco é local e somente
            # leitura, então interpolar é seguro. `ExecutorSQL.executar` não
            # aceita parâmetros — o segundo argumento dele é o limite de linhas.
            escapado = valor.replace("'", "''")
            contagem = executor.executar(
                f'SELECT COUNT(*) FROM "{tabela}" WHERE "{coluna}" = \'{escapado}\''
            )
            if contagem.sucesso and contagem.linhas and contagem.linhas[0][0] == 0:
                sinais.append(
                    ("literal_ausente", f"{tabela}.{coluna} = '{valor}' nao existe na base")
                )

    return {"sinais": sinais, "linhas": linhas}


def bloco(indice: int, pergunta: dict, resultado: dict) -> str:
    sinais = resultado["sinais"]
    linhas = resultado["linhas"]

    rotulos = ", ".join(f"`{nome}`" for nome, _ in sinais) if sinais else "nenhum"
    texto = [
        f"## Caso {indice} — q{pergunta.get('question_id')} "
        f"(`{pergunta.get('db_id')}`, {pergunta.get('dificuldade')})",
        "",
        f"**Suspeita:** {rotulos} · **Linhas devolvidas:** "
        f"{linhas if linhas is not None else '—'}",
        "",
        f"**Pergunta.** {pergunta.get('pergunta')}",
        "",
    ]

    evidence = pergunta.get("evidence_bird")
    if evidence:
        texto += [f"**Contexto que o BIRD fornece (`evidence`).** {evidence}", ""]

    if sinais:
        texto += ["**Sinais:**", ""]
        texto += [f"- `{nome}` — {detalhe}" for nome, detalhe in sinais]
        texto.append("")

    texto += [
        "**Consulta de referência:**",
        "",
        "```sql",
        (pergunta.get("sql_gabarito") or "").strip(),
        "```",
        "",
        VEREDITO + " ",
        "",
        "---",
        "",
    ]
    return "\n".join(texto)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bateria", default=str(PERGUNTAS / "completa_195.json"))
    parser.add_argument("--dominio", action="append", help="restinge a um domínio")
    args = parser.parse_args()

    with open(args.bateria, encoding="utf-8") as f:
        bateria = json.load(f)

    dominios = args.dominio or DOMINIOS
    bateria = [p for p in bateria if p.get("db_id") in dominios]

    # O executor é aberto por domínio, e não por pergunta: abrir a conexão 195
    # vezes dominaria o tempo de execução.
    avaliados = []
    for dominio in dominios:
        do_dominio = [p for p in bateria if p.get("db_id") == dominio]
        if not do_dominio:
            continue
        for pergunta in do_dominio:
            avaliados.append((pergunta, triagem(pergunta, dominio)))

    # Ordena por quantidade de sinais: a revisão humana começa pelo mais suspeito.
    avaliados.sort(key=lambda par: -len(par[1]["sinais"]))

    contagem = collections.Counter(
        nome for _, r in avaliados for nome, _ in r["sinais"]
    )

    AUDITORIA.mkdir(parents=True, exist_ok=True)
    destino = AUDITORIA / "gabarito.md"

    partes = [INSTRUCOES, f"Perguntas auditadas: **{len(avaliados)}**\n"]
    partes.append("## Resumo dos sinais\n")
    if contagem:
        partes.append("| Sinal | Casos |")
        partes.append("|---|---|")
        for nome, n in contagem.most_common():
            partes.append(f"| `{nome}` | {n} |")
    else:
        partes.append("Nenhum sinal levantado.")
    partes.append("\n---\n")

    for i, (pergunta, resultado) in enumerate(avaliados, 1):
        partes.append(bloco(i, pergunta, resultado))

    destino.write_text("\n".join(partes), encoding="utf-8")

    print("=" * 70)
    print("TRIAGEM DO GABARITO")
    print("=" * 70)
    print(f"\n  perguntas auditadas: {len(avaliados)}")
    if contagem:
        print("\n  sinais levantados:")
        for nome, n in contagem.most_common():
            print(f"    {nome:20} {n:>4}")
    com_sinal = sum(1 for _, r in avaliados if r["sinais"])
    print(f"\n  casos com ao menos um sinal: {com_sinal}")
    print(f"\nDocumento: {destino}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
