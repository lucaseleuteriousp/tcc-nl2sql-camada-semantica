#!/usr/bin/env python3
"""Gera a bateria de perguntas a partir do `dev.json` do BIRD.

O piloto (`piloto_30.json`) foi montado à mão para estimar custo. Este script gera
a bateria completa do recorte, com os mesmos campos e o mesmo formato, para
que o experimento possa rodar sobre as 195 perguntas que a Metodologia descreve.

O recorte são os dois domínios de `DOMINIOS`, escolhidos por serem os analisados
em `bird_noise_2024` — o que permite tratar o nível de ruído conhecido da base
como característica documentada, e não como fator desconhecido.

Campos, e a origem de cada um no BIRD:

    question_id   <- question_id
    db_id         <- db_id
    pergunta      <- question
    sql_gabarito  <- SQL
    dificuldade   <- difficulty
    evidence_bird <- evidence   (guardado para referência, não entregue ao agente)
    usar_evidence <- sempre `false`

Uso:
    python scripts/10_gerar_bateria.py
    python scripts/10_gerar_bateria.py --saida experiments/perguntas/completa_195.json
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import BRONZE, DOMINIOS, PERGUNTAS  # noqa: E402

DEV_JSON = BRONZE / "extraido" / "dev.json"

DIFICULDADES = ["simple", "moderate", "challenging"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--saida", default=str(PERGUNTAS / "completa_195.json"), help="caminho de saída"
    )
    args = parser.parse_args()

    if not DEV_JSON.exists():
        print(f"dev.json nao encontrado em {DEV_JSON}")
        print("Rode scripts/01_ingestao_bronze.py primeiro.")
        return 1

    with open(DEV_JSON, encoding="utf-8") as f:
        dev = json.load(f)

    recorte = [q for q in dev if q.get("db_id") in DOMINIOS]

    # Ordenar por `question_id` torna a geração reproduzível: sem isso, a ordem
    # da bateria dependeria da ordem do arquivo de origem, e duas gerações do
    # mesmo recorte poderiam produzir arquivos diferentes.
    recorte.sort(key=lambda q: q["question_id"])

    bateria = [
        {
            "question_id": q["question_id"],
            "db_id": q["db_id"],
            "pergunta": q["question"],
            "sql_gabarito": q["SQL"],
            "dificuldade": q["difficulty"],
            "evidence_bird": q.get("evidence", ""),
            # O campo `evidence` não é entregue em cenário nenhum, porque funciona como
            # uma camada semântica ad-hoc junto à pergunta e comprimiria a
            # diferença entre os cenários.
            "usar_evidence": False,
        }
        for q in recorte
    ]

    destino = Path(args.saida)
    destino.parent.mkdir(parents=True, exist_ok=True)
    with open(destino, "w", encoding="utf-8") as f:
        json.dump(bateria, f, ensure_ascii=False, indent=1)

    por_dominio = collections.Counter(p["db_id"] for p in bateria)
    por_dificuldade = collections.Counter(p["dificuldade"] for p in bateria)
    cruzado = collections.Counter((p["db_id"], p["dificuldade"]) for p in bateria)

    print("=" * 70)
    print("BATERIA GERADA")
    print("=" * 70)
    print(f"\n  Total de perguntas: {len(bateria)}")
    print(f"  Com evidence      : {sum(1 for p in bateria if p['evidence_bird'])}")
    print(f"  Com usar_evidence : {sum(1 for p in bateria if p['usar_evidence'])}")

    print(f"\n  {'Domínio':22} " + " ".join(f"{d:>11}" for d in DIFICULDADES) + f" {'total':>7}")
    print("  " + "-" * 66)
    for dominio in sorted(por_dominio):
        linha = " ".join(f"{cruzado[(dominio, d)]:>11}" for d in DIFICULDADES)
        print(f"  {dominio:22} {linha} {por_dominio[dominio]:>7}")
    print("  " + "-" * 66)
    linha = " ".join(f"{por_dificuldade[d]:>11}" for d in DIFICULDADES)
    print(f"  {'TOTAL':22} {linha} {len(bateria):>7}")

    print(f"\nGravado em: {destino}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
