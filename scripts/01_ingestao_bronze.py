#!/usr/bin/env python3
"""Ingestão — camada Bronze.

Extrai do dev.zip do BIRD apenas os domínios do recorte experimental
(DOMINIOS em config/settings.py), preservando o dado cru sem transformação.

Bronze = dado imutável, como veio da fonte. Não há limpeza nem tipagem aqui.

O dev.zip do BIRD tem estrutura aninhada:
    dev_20240627/dev.json              -> perguntas + SQL gabarito
    dev_20240627/dev_tables.json       -> schema + descrições de coluna
    dev_20240627/dev.sql               -> DDL de todos os bancos
    dev_20240627/dev_databases.zip     -> bancos SQLite + database_description/

Uso:
    python scripts/01_ingestao_bronze.py --inspecionar   # só lista o conteúdo
    python scripts/01_ingestao_bronze.py                 # extrai o recorte
"""

import argparse
import io
import json
import shutil
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.settings import BRONZE, DOMINIOS  # noqa: E402

ZIP = BRONZE / "bird_dev.zip"
PREFIXO = "dev_20240627"  # diretório raiz dentro do zip
DESTINO = BRONZE / "extraido"
MANIFESTO = BRONZE / "MANIFESTO.json"

# arquivos globais que sempre entram (contêm todas as perguntas e schemas)
GLOBAIS = ["dev.json", "dev_tables.json", "dev.sql"]


def listar(caminho_zip: Path) -> list[str]:
    with zipfile.ZipFile(caminho_zip) as z:
        return z.namelist()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--inspecionar", action="store_true",
                    help="lista o conteúdo dos zips e sai")
    args = ap.parse_args()

    if not ZIP.exists():
        print(f"ERRO: {ZIP} não encontrado.")
        return 1

    nomes = listar(ZIP)

    if args.inspecionar:
        print(f"Entradas no dev.zip: {len(nomes)}")
        for n in nomes:
            print("  ", n)
        # inspeciona o zip aninhado dos bancos
        interno = f"{PREFIXO}/dev_databases.zip"
        if interno in nomes:
            with zipfile.ZipFile(ZIP) as z:
                dados = z.read(interno)
            with zipfile.ZipFile(io.BytesIO(dados)) as zz:
                bancos = zz.namelist()
            print(f"\nEntradas em {interno}: {len(bancos)}")
            # bancos ficam em dev_databases/<db_id>/
            raizes = sorted({Path(n).parts[1] for n in bancos
                             if len(Path(n).parts) > 1
                             and Path(n).parts[0] == "dev_databases"})
            print(f"\nBancos disponíveis ({len(raizes)}):")
            for r in raizes:
                marca = "  <== RECORTE" if r in DOMINIOS else ""
                print("  ", r, marca)

        # confere quais domínios existem no dev.json
        with zipfile.ZipFile(ZIP) as z:
            dev = json.loads(z.read(f"{PREFIXO}/dev.json"))
        presentes = sorted({q["db_id"] for q in dev})
        print(f"\nDomínios presentes no dev.json: {len(presentes)}")
        for d in DOMINIOS:
            n = sum(1 for q in dev if q["db_id"] == d)
            print(f"   {d}: {n} perguntas  {'OK' if n else 'AUSENTE'}")
        return 0

    if DESTINO.exists():
        shutil.rmtree(DESTINO)
    DESTINO.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(ZIP) as z:
        # 1. arquivos globais
        for g in GLOBAIS:
            membro = f"{PREFIXO}/{g}"
            if membro in nomes:
                (DESTINO / g).write_bytes(z.read(membro))
                print(f"  extraído: {g}")

        # 2. bancos do recorte, a partir do zip aninhado
        dados = z.read(f"{PREFIXO}/dev_databases.zip")

    with zipfile.ZipFile(io.BytesIO(dados)) as zz:
        alvos = [n for n in zz.namelist()
                 if not n.endswith("/")
                 and "__MACOSX" not in Path(n).parts      # artefatos do macOS
                 and not Path(n).name.startswith(".")     # .DS_Store
                 and any(d in Path(n).parts for d in DOMINIOS)]
        for n in alvos:
            # remove o prefixo "dev_databases/" para não duplicar o nível
            partes = Path(n).parts
            rel = Path(*partes[1:]) if partes[0] == "dev_databases" else Path(n)
            saida = DESTINO / "dev_databases" / rel
            saida.parent.mkdir(parents=True, exist_ok=True)
            saida.write_bytes(zz.read(n))
        print(f"  extraídos {len(alvos)} arquivos de banco")

    # manifesto de proveniência — exigência de reprodutibilidade
    manifesto = {
        "fonte": "BIRD dev.zip",
        "url": "https://bird-bench.oss-cn-beijing.aliyuncs.com/dev.zip",
        "versao_interna": PREFIXO,
        "extraido_em": datetime.now(timezone.utc).isoformat(),
        "dominios": DOMINIOS,
        "tamanho_bytes_zip": ZIP.stat().st_size,
        "arquivos_bancos": len(alvos),
        "arquivos_globais": GLOBAIS,
    }
    MANIFESTO.write_text(json.dumps(manifesto, indent=2, ensure_ascii=False))

    print(f"\nBronze em: {DESTINO}")
    print(f"Manifesto: {MANIFESTO}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
