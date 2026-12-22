"""Montagem do contexto entregue ao agente.

Este é o ponto em que os dois cenários se distinguem, e portanto o único lugar
do código em que o tratamento experimental é aplicado.

- T0 (documentação básica): esquema, tipos, chaves e descrições de coluna e valor
  disponíveis. Corresponde ao que um catálogo de dados convencional oferece.
- T1 (camada semântica): T0 acrescido dos artefatos de
  `src/camada_semantica/` — métricas canônicas, caminhos de join, regras de
  negócio e exemplos de consulta resolvidos.

O campo `evidence` do BIRD não entra em nenhum dos cenários. Ele traz definições de
métrica e sinônimos junto da pergunta, e mantê-lo daria aos dois cenários parte do
que o experimento quer medir. A bateria marca `usar_evidence: false` em todas as
perguntas.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional

from config.settings import BRONZE, CAMADA_SEMANTICA

DIR_ESQUEMAS = BRONZE / "extraido" / "dev_tables.json"
DIR_DESCRICOES = BRONZE / "extraido" / "dev_databases"

# Ordem de leitura dos artefatos da camada semântica. A ordem importa: o índice
# de tabelas e as relações vêm antes das regras de negócio, porque é assim que
# um analista leria a documentação.
ARTEFATOS_CAMADA = [
    ("GENERAL_TABLE_SCHEMAS.md", "Visão geral das tabelas"),
    ("TABLES_RELATIONS.md", "Relacionamentos e caminhos de join"),
    ("BUSINESS_RULES.md", "Métricas canônicas e regras de negócio"),
]

# Tabelas de cada domínio, na ordem em que os schemas entram no contexto. A
# ordem é fixa para que o hash de versão da camada seja estável, e segue a
# leitura natural do modelo: primeiro a dimensão que dá contexto, depois os
# fatos, e por último as tabelas de apoio.
TABELAS_POR_DOMINIO = {
    "financial": [
        "district",
        "account",
        "client",
        "disp",
        "loan",
        "trans",
        "card",
        "order",
    ],
    "california_schools": ["schools", "frpm", "satscores"],
}

ARTEFATOS_EXEMPLOS = [
    "query_examples/financial.md",
    "query_examples/california_schools.md",
]


@dataclass
class Contexto:
    """Contexto montado para uma execução, com a proveniência registrada.

    `hash_conteudo` é gravado no log de execução: assegura que uma alteração
    silenciosa na documentação não passe despercebida entre coletas.
    """

    cenario: str
    texto: str
    hash_conteudo: str
    versao_camada: Optional[str] = None


@lru_cache(maxsize=4)
def carregar_esquema(dominio: str) -> str:
    """Formata o esquema do domínio a partir do dev_tables.json do BIRD.

    Devolve nomes de tabela e coluna com tipo e chave, mais as descrições de
    coluna e de valor do Database Description File. É a base do Cenário 1.
    """
    with open(DIR_ESQUEMAS, encoding="utf-8") as f:
        todos = json.load(f)

    entrada = next((e for e in todos if e["db_id"] == dominio), None)
    if entrada is None:
        raise ValueError(f"Dominio '{dominio}' ausente em {DIR_ESQUEMAS}")

    descricoes = _carregar_descricoes(dominio)
    tabelas = entrada["table_names_original"]
    colunas = entrada["column_names_original"]
    tipos = entrada["column_types"]
    chaves_primarias = set(entrada.get("primary_keys", []))
    # `foreign_keys` é uma lista de pares [origem, destino], ambos índices
    # globais em `column_names_original`.
    chaves_estrangeiras = {
        par[0]: par[1] for par in entrada.get("foreign_keys", [])
    }

    # Agrupa as colunas por tabela. O índice -1 é a pseudo-coluna "*", que o
    # BIRD usa como marcador e não como coluna real.
    por_tabela: Dict[int, List[int]] = {}
    for idx, (tab_idx, _nome) in enumerate(colunas):
        if tab_idx == -1:
            continue
        por_tabela.setdefault(tab_idx, []).append(idx)

    linhas = [f"Banco: {dominio}", ""]
    for tab_idx, nome_tabela in enumerate(tabelas):
        linhas.append(f"Tabela {nome_tabela}")
        for col_idx in por_tabela.get(tab_idx, []):
            _, nome_coluna = colunas[col_idx]
            tipo = tipos[col_idx]
            marcas = []
            if col_idx in chaves_primarias:
                marcas.append("PK")
            if col_idx in chaves_estrangeiras:
                destino = colunas[chaves_estrangeiras[col_idx]]
                marcas.append(f"FK->{tabelas[destino[0]]}.{destino[1]}")
            sufixo = f" [{', '.join(marcas)}]" if marcas else ""
            descricao = descricoes.get((nome_tabela, nome_coluna), "")
            texto_desc = f" -- {descricao}" if descricao else ""
            linhas.append(f"  {nome_coluna} ({tipo}){sufixo}{texto_desc}")
        linhas.append("")

    return "\n".join(linhas).rstrip()


@lru_cache(maxsize=4)
def _carregar_descricoes(dominio: str) -> Dict[tuple, str]:
    """Lê o Database Description File e devolve {(tabela, coluna): descrição}.

    O arquivo descreve coluna, formato e valores. A descrição de valor é
    concatenada à de coluna porque, no Cenário 1, ambas cumprem o mesmo papel:
    explicar o que o campo contém.
    """
    dir_desc = DIR_DESCRICOES / dominio / "database_description"
    descricoes: Dict[tuple, str] = {}
    if not dir_desc.is_dir():
        return descricoes

    for caminho in sorted(dir_desc.glob("*.csv")):
        tabela = caminho.stem
        with open(caminho, encoding="utf-8-sig", newline="") as f:
            for linha in csv.DictReader(f):
                coluna = (linha.get("original_column_name") or "").strip()
                if not coluna:
                    continue
                partes = [
                    (linha.get("column_description") or "").strip(),
                    (linha.get("value_description") or "").strip(),
                ]
                texto = " ".join(p for p in partes if p)
                if texto:
                    descricoes[(tabela, coluna)] = " ".join(texto.split())

    return descricoes


@lru_cache(maxsize=1)
def carregar_camada_semantica() -> str:
    """Concatena os artefatos da camada semântica em um único bloco.

    O conteúdo é lido do disco a cada processo: a camada é o tratamento
    experimental, e alterá-la altera o experimento. Por isso o retorno é
    cacheado apenas dentro do processo.
    """
    partes: List[str] = []
    for nome, titulo in ARTEFATOS_CAMADA:
        caminho = CAMADA_SEMANTICA / nome
        if caminho.exists():
            partes.append(f"## {titulo}\n\n{caminho.read_text(encoding='utf-8').strip()}")
    return "\n\n---\n\n".join(partes)


@lru_cache(maxsize=4)
def carregar_schemas_de_tabela(dominio: str) -> str:
    """Concatena os schemas das tabelas de um domínio.

    É o detalhamento por tabela: definição de cada coluna, valores de status,
    armadilhas e notas de qualidade. Sem ele o agente sabe que a tabela existe,
    mas não o que cada coluna significa — e é aí que a maior parte dos erros de
    alinhamento semântico acontece, sobretudo quando o valor armazenado é um
    código (`A3`, `'POPLATEK PO OBRATU'`, `1` em vez de `'Y'`).
    """
    partes: List[str] = []
    for tabela in TABELAS_POR_DOMINIO.get(dominio, []):
        caminho = CAMADA_SEMANTICA / "table_schemas" / f"{tabela}.md"
        if caminho.exists():
            partes.append(caminho.read_text(encoding="utf-8").strip())
    return "\n\n---\n\n".join(partes)


@lru_cache(maxsize=2)
def carregar_exemplos(dominio: str) -> str:
    """Lê os exemplos de consulta do domínio, quando existirem."""
    caminho = CAMADA_SEMANTICA / "query_examples" / f"{dominio}.md"
    if not caminho.exists():
        return ""
    return caminho.read_text(encoding="utf-8").strip()


def versao_camada_semantica() -> str:
    """Hash do conteúdo da camada semântica, para o log de reprodutibilidade.

    Cobre os artefatos globais, os schemas de todas as tabelas dos dois domínios
    e os exemplos. Incluir os schemas é essencial: sem eles, editar um schema
    não mudaria a versão registrada, e duas coletas com camadas diferentes
    ficariam indistinguíveis no log.
    """
    import hashlib

    conteudo = (
        carregar_camada_semantica()
        + "".join(
            carregar_schemas_de_tabela(d) for d in sorted(TABELAS_POR_DOMINIO)
        )
        + "".join(carregar_exemplos(d) for d in sorted(TABELAS_POR_DOMINIO))
    )
    return hashlib.sha256(conteudo.encode("utf-8")).hexdigest()[:16]


def montar_contexto(
    dominio: str,
    cenario: str,
    evidence: Optional[str] = None,
) -> Contexto:
    """Monta o contexto de um cenário para um domínio.

    Args:
        dominio: `financial` ou `california_schools`.
        cenario: `T0` (documentação básica) ou `T1` (camada semântica).
        evidence: campo `evidence` da pergunta no BIRD. Só é injetado quando
            fornecido; a bateria em uso não o utiliza — ver a nota no topo.
    """
    if cenario not in ("T0", "T1"):
        raise ValueError(f"Cenario invalido: {cenario!r}. Use 'T0' ou 'T1'.")

    import hashlib

    blocos = [carregar_esquema(dominio)]

    if evidence:
        blocos.append(
            "## Observação associada à pergunta\n\n"
            f"{evidence.strip()}"
        )

    versao = None
    if cenario == "T1":
        blocos.append(carregar_camada_semantica())
        # Os schemas por tabela entram depois dos artefatos globais e antes dos
        # exemplos: o agente lê primeiro a visão geral, depois o detalhamento de
        # cada tabela, e só então as consultas resolvidas.
        schemas = carregar_schemas_de_tabela(dominio)
        if schemas:
            blocos.append(f"## Schemas das tabelas\n\n{schemas}")
        exemplos = carregar_exemplos(dominio)
        if exemplos:
            blocos.append(f"## Exemplos de consulta resolvidos\n\n{exemplos}")
        versao = versao_camada_semantica()

    texto = "\n\n---\n\n".join(b for b in blocos if b)
    hash_conteudo = hashlib.sha256(texto.encode("utf-8")).hexdigest()[:16]

    return Contexto(
        cenario=cenario,
        texto=texto,
        hash_conteudo=hash_conteudo,
        versao_camada=versao,
    )
