"""Classificação determinística dos erros de alinhamento semântico.

Categoriza as consultas classificadas como **incorretas** (IR) — as que executam
sem erro e ainda assim produzem resultado distinto do gabarito. É a dimensão
qualitativa do trabalho: a taxa de alucinação diz *quanto* o agente erra, e a
taxonomia diz *de que natureza* é o erro.

O procedimento é o descrito no referencial (seção de detecção e validação):
extrair das duas consultas as tabelas, colunas, junções, agregações, projeções e
predicados; normalizar; e comparar. **Não usa LLM** — é regra determinística, e
por isso é reproduzível e auditável. O resultado não passou
por um segundo avaliador.

Sobre a normalização, que é onde mora a dificuldade: duas consultas podem ser
escritas de formas distintas e ainda assim serem a mesma consulta. `A JOIN B ON
A.x = B.y` e `B JOIN A ON B.y = A.x` são equivalentes, assim como `T2.School`
e `schools.School` quando `T2` é alias de `schools`. A comparação é feita sobre
formas normalizadas justamente para não acusar diferença onde só há variação de
escrita — e a Execution Accuracy, que compara resultados e não texto, segue a
mesma lógica.

Quando mais de uma dimensão difere, prevalece a de origem mais provável: uma
junção errada faz o resultado divergir por si, e classificar o caso pelo
predicado que também mudou apontaria o sintoma em vez da causa.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

import sqlglot
from sqlglot import exp

# Mesmos nomes usados por `metricas.CATEGORIAS_ERRO` e gravados no registro.
CATEGORIA_JUNCAO = "wrong_join_path"
CATEGORIA_PREDICADO = "predicate_misalignment"
CATEGORIA_AGREGACAO = "aggregation_mismatch"
CATEGORIA_PROJECAO = "projection_omission"

# Valor gravado quando a comparação estrutural não encontra diferença. O caso
# existe: uma consulta pode diferir do gabarito em algo que esta análise não
# captura, ou o próprio gabarito pode estar errado. Fica explícito para ser
# auditado em vez de virar uma categoria qualquer.
CATEGORIA_INDETERMINADA = "indeterminada"

DIALETO_PADRAO = "sqlite"

# Ordem de precedência na atribuição. A junção vem primeiro por ser a falha de
# origem: com o caminho de junção errado, o resultado diverge independentemente
# do resto, e apontar predicado ou projeção seria apontar o sintoma.
PRECEDENCIA = [
    CATEGORIA_JUNCAO,
    CATEGORIA_PREDICADO,
    CATEGORIA_AGREGACAO,
    CATEGORIA_PROJECAO,
]

# Operadores de comparação equivalentes quando os lados são trocados.
_INVERSO = {">": "<", "<": ">", ">=": "<=", "<=": ">="}

# O nome da chave do FROM em `Select.args` mudou entre versões do sqlglot
# (`from` até a 25, `from_` a partir da 26). Resolver pelo `arg_types` da própria
# classe evita depender da versão instalada — ler a chave errada devolve `None`
# silenciosamente, e a canonicalização deixaria de acontecer sem erro nenhum.
CHAVE_FROM = "from_" if "from_" in exp.Select.arg_types else "from"


@dataclass
class PerfilSQL:
    """Estrutura normalizada de uma consulta, para comparação entre duas."""

    tabelas: Set[str] = field(default_factory=set)
    juncoes: Set[str] = field(default_factory=set)
    predicados: Set[str] = field(default_factory=set)
    agregacoes: Set[str] = field(default_factory=set)
    agrupamentos: Set[str] = field(default_factory=set)
    projecao: List[str] = field(default_factory=list)


def perfilar(sql: str, dialeto: str = DIALETO_PADRAO) -> Optional[PerfilSQL]:
    """Extrai o perfil estrutural de uma consulta.

    Devolve `None` quando a consulta não parseia. Isso não deveria acontecer nas
    consultas classificadas como IR, já que elas executaram — mas o parser pode
    ser mais estrito que o SQLite, e o caso precisa ser distinguido de uma
    consulta sem diferenças estruturais.
    """
    try:
        arvores = sqlglot.parse(sql, dialect=dialeto)
    except Exception:  # noqa: BLE001 — o parser é externo e falha de várias formas
        return None

    arvores = [a for a in arvores if a is not None]
    if not arvores:
        return None

    perfil = PerfilSQL()
    for arvore in arvores:
        aliases = _mapa_aliases(arvore)
        perfil.tabelas |= {t.name.lower() for t in arvore.find_all(exp.Table) if t.name}
        perfil.juncoes |= _juncoes(arvore, aliases)
        perfil.predicados |= _predicados(arvore, aliases)
        perfil.agregacoes |= _agregacoes(arvore, aliases)
        perfil.agrupamentos |= _agrupamentos(arvore, aliases)
        perfil.projecao += _projecao(arvore, aliases)

    return perfil


def classificar(
    sql_gerado: str,
    sql_gabarito: str,
    dialeto: str = DIALETO_PADRAO,
) -> str:
    """Atribui uma categoria ao desvio entre a consulta gerada e o gabarito.

    A comparação é por dimensão e na ordem de precedência: a primeira que
    divergir define a categoria. Devolve `CATEGORIA_INDETERMINADA` quando nada
    diverge — situação que precisa de auditoria, não de rótulo arbitrário.
    """
    gerado = perfilar(sql_gerado, dialeto)
    gabarito = perfilar(sql_gabarito, dialeto)

    if gerado is None or gabarito is None:
        return CATEGORIA_INDETERMINADA

    divergencias = {
        CATEGORIA_JUNCAO: gerado.juncoes != gabarito.juncoes,
        CATEGORIA_PREDICADO: gerado.predicados != gabarito.predicados,
        CATEGORIA_AGREGACAO: (
            gerado.agregacoes != gabarito.agregacoes
            or gerado.agrupamentos != gabarito.agrupamentos
        ),
        CATEGORIA_PROJECAO: gerado.projecao != gabarito.projecao,
    }

    for categoria in PRECEDENCIA:
        if divergencias[categoria]:
            return categoria

    return CATEGORIA_INDETERMINADA


def detalhar(
    sql_gerado: str,
    sql_gabarito: str,
    dialeto: str = DIALETO_PADRAO,
) -> Dict[str, object]:
    """Explica a classificação, listando o que divergiu em cada dimensão.

    Existe para a auditoria prevista na Metodologia: um rótulo sem justificativa
    não é verificável por um segundo avaliador.
    """
    gerado = perfilar(sql_gerado, dialeto)
    gabarito = perfilar(sql_gabarito, dialeto)

    if gerado is None or gabarito is None:
        return {
            "categoria": CATEGORIA_INDETERMINADA,
            "motivo": "consulta nao parseavel",
            "divergencias": {},
        }

    dimensoes = {
        "juncoes": (gerado.juncoes, gabarito.juncoes),
        "predicados": (gerado.predicados, gabarito.predicados),
        "agregacoes": (gerado.agregacoes, gabarito.agregacoes),
        "agrupamentos": (gerado.agrupamentos, gabarito.agrupamentos),
        "projecao": (set(gerado.projecao), set(gabarito.projecao)),
    }

    divergencias = {}
    for nome, (obtido, esperado) in dimensoes.items():
        if obtido != esperado:
            divergencias[nome] = {
                "faltando_no_gerado": sorted(esperado - obtido),
                "sobrando_no_gerado": sorted(obtido - esperado),
            }

    return {
        "categoria": classificar(sql_gerado, sql_gabarito, dialeto),
        "divergencias": divergencias,
        "tabelas_gerado": sorted(gerado.tabelas),
        "tabelas_gabarito": sorted(gabarito.tabelas),
    }


# --- Extração e normalização -------------------------------------------------


def _mapa_aliases(arvore: exp.Expression) -> Dict[str, str]:
    """Mapeia cada alias de tabela para o nome real que ele referencia.

    Sem isso, `T2.School` e `schools.School` seriam tratados como colunas
    distintas, e toda consulta com alias pareceria divergente da que não usa.
    """
    mapa: Dict[str, str] = {}
    for tabela in arvore.find_all(exp.Table):
        if tabela.name and tabela.alias:
            mapa[tabela.alias.lower()] = tabela.name.lower()
    return mapa


def _coluna_normalizada(coluna: exp.Column, aliases: Dict[str, str]) -> str:
    """Nome de coluna com o alias resolvido para o nome real da tabela."""
    tabela = (coluna.table or "").lower()
    nome = (coluna.name or "").lower()
    if tabela:
        return f"{aliases.get(tabela, tabela)}.{nome}"
    return nome


def _expressao_normalizada(no: exp.Expression, aliases: Dict[str, str]) -> str:
    """Forma textual estável de uma expressão, com aliases resolvidos.

    Percorre as colunas e as substitui pela forma resolvida, preservando o resto
    da expressão. Assim `T1.\`Free Meal Count (K-12)\`` e
    `frpm.\`Free Meal Count (K-12)\`` produzem a mesma string.
    """
    # Uma projeção que é a própria coluna (`SELECT T1.School`) não tem
    # descendentes, e `find_all` não devolve o nó de partida: sem este atalho,
    # toda consulta com alias pareceria divergir de uma sem alias.
    if isinstance(no, exp.Column):
        return _coluna_normalizada(no, aliases)

    copia = no.copy()

    for coluna in list(copia.find_all(exp.Column)):
        resolvida = _coluna_normalizada(coluna, aliases)
        tabela, _, nome = resolvida.rpartition(".")
        coluna.replace(exp.column(nome, table=tabela or None))

    _canonicalizar_juncoes(copia)
    _canonicalizar_igualdades(copia)
    _minusculizar_identificadores(copia)
    return _colapsar_espacos(copia.sql(dialect=DIALETO_PADRAO))


def _colapsar_espacos(texto: str) -> str:
    return " ".join(texto.split())


def _canonicalizar_juncoes(arvore: exp.Expression) -> None:
    """Reordena as tabelas de cada SELECT por nome, dentro de uma subconsulta.

    `A JOIN B ON x` e `B JOIN A ON x` são a mesma junção interna, mas renderizam
    diferente — e como a comparação é textual sobre a árvore renderizada, a
    variação de escrita virava um falso positivo de predicado. Medido no piloto:
    4 dos 79 casos de IR tinham diff de predicado que era só reordenação, e
    foram rotulados `predicate_misalignment` por causa disso.

    Só junções internas são comutativas. Junção externa tem a ordem definida pelo
    `LEFT`/`RIGHT` e o lado, então reordenar produziria equivalência falsa — nesse
    caso a árvore é deixada como está.
    """
    for select in list(arvore.find_all(exp.Select)):
        origem = select.args.get(CHAVE_FROM)
        juncoes = list(select.args.get("joins") or [])
        if origem is None or not juncoes:
            continue

        if any(j.side or (j.kind or "").lower() not in ("", "inner", "cross") for j in juncoes):
            continue

        tabelas = [origem.this] + [j.this for j in juncoes]
        if not all(isinstance(t, exp.Table) and t.name for t in tabelas):
            continue

        # As condições de junção são combinadas por `AND`, então a qual junção
        # cada uma se prende é arbitrário; o que precisa ser preservado é o
        # conjunto. Reatribuí-las na ordem nova mantém a semântica.
        condicoes = [j.args.get("on") for j in juncoes]
        condicoes = [c for c in condicoes if c is not None]

        ordem = sorted(
            range(len(tabelas)),
            key=lambda i: (tabelas[i].name.lower(), (tabelas[i].alias or "").lower()),
        )
        # O alias é um rótulo arbitrário: `t3` e `t4` designam a mesma tabela em
        # consultas equivalentes escritas em ordem diferente. Como as colunas já
        # foram resolvidas para o nome real antes desta passada, remover o alias
        # não perde informação e elimina a última fonte de variação textual.
        tabelas = [tabelas[i].copy() for i in ordem]
        for tabela in tabelas:
            tabela.set("alias", None)

        select.set(CHAVE_FROM, exp.From(this=tabelas[0]))
        select.set(
            "joins",
            [
                exp.Join(
                    this=tabela,
                    on=condicoes[i] if i < len(condicoes) else None,
                    kind="INNER",
                )
                for i, tabela in enumerate(tabelas[1:])
            ],
        )


def _canonicalizar_igualdades(arvore: exp.Expression) -> None:
    """Ordena os lados de cada igualdade, para que `a = b` e `b = a` rendam o mesmo texto.

    Complementa a canonicalização das junções: mesmo com as tabelas na mesma
    ordem, a condição `ON p.k = q.k` e a sua escrita invertida `ON q.k = p.k`
    produziriam textos diferentes e um falso positivo de predicado.
    """
    for igualdade in arvore.find_all(exp.EQ):
        esquerda, direita = igualdade.this, igualdade.expression
        if esquerda.sql(dialect=DIALETO_PADRAO) > direita.sql(dialect=DIALETO_PADRAO):
            igualdade.set("this", direita.copy())
            igualdade.set("expression", esquerda.copy())


def _minusculizar_identificadores(arvore: exp.Expression) -> None:
    """Baixa a caixa de nomes de tabela, coluna e alias, preservando os literais.

    Literais de texto **não** são normalizados, e a distinção importa. O SQLite
    compara texto com sensibilidade a caixa: `A3 = 'north Bohemia'` e
    `A3 = 'North Bohemia'` devolvem conjuntos diferentes. Normalizar a caixa dos
    literais esconderia um erro real do modelo — medido no piloto, o modelo
    escreveu `'North Bohemia'` e a base só tem `'north Bohemia'`, de modo que a
    consulta não casou nenhuma linha. O gabarito estava certo e o modelo errado,
    e o classificador precisa enxergar isso para rotular como predicado.
    """
    for identificador in arvore.find_all(exp.Identifier):
        if isinstance(identificador.this, str):
            identificador.set("this", identificador.this.lower())


def _juncoes(arvore: exp.Expression, aliases: Dict[str, str]) -> Set[str]:
    """Igualdades que compõem os caminhos de junção.

    Cada igualdade vira uma string com os lados ordenados, para que a ordem dos
    operandos não seja lida como diferença: `A.x = B.y` e `B.y = A.x` descrevem a
    mesma aresta.
    """
    arestas: Set[str] = set()

    for juncao in arvore.find_all(exp.Join):
        condicao = juncao.args.get("on")
        if condicao is None:
            # Junção sem ON (produto cartesiano ou USING). Registrar o fato é
            # melhor que ignorar: é uma diferença de caminho de junção.
            tabela = juncao.this
            nome = tabela.alias.lower() if getattr(tabela, "alias", "") else ""
            arestas.add(f"sem-on:{nome or 'tabela'}")
            continue

        for igualdade in condicao.find_all(exp.EQ):
            lados = sorted(
                [
                    _lado_de_igualdade(igualdade.this, aliases),
                    _lado_de_igualdade(igualdade.expression, aliases),
                ]
            )
            arestas.add("=".join(lados))

    return arestas


def _lado_de_igualdade(no: exp.Expression, aliases: Dict[str, str]) -> str:
    if isinstance(no, exp.Column):
        return _coluna_normalizada(no, aliases)
    return _expressao_normalizada(no, aliases)


def _predicados(arvore: exp.Expression, aliases: Dict[str, str]) -> Set[str]:
    """Condições de filtro, normalizadas.

    Recolhe de toda a árvore, incluindo subconsultas: o que se compara é o
    conjunto de filtros que a consulta aplica, não em que nível cada um aparece.
    """
    predicados: Set[str] = set()

    for condicao in arvore.find_all(exp.Where):
        predicados |= _condicoes_de(condicao.this, aliases)

    for condicao in arvore.find_all(exp.Having):
        predicados |= _condicoes_de(condicao.this, aliases)

    return predicados


def _condicoes_de(no: exp.Expression, aliases: Dict[str, str]) -> Set[str]:
    """Quebra uma condição em átomos, para comparar sem depender do agrupamento.

    `A AND B` e `B AND A` são o mesmo filtro. Quebrar em átomos e comparar como
    conjunto evita acusar diferença por ordem ou por aninhamento dos `AND`/`OR`.
    """
    if isinstance(no, exp.And):
        return _condicoes_de(no.this, aliases) | _condicoes_de(no.expression, aliases)
    return {_normalizar_comparacao(no, aliases)}


def _normalizar_comparacao(no: exp.Expression, aliases: Dict[str, str]) -> str:
    """Forma canônica de uma comparação, com a direção do operador resolvida."""
    if isinstance(no, (exp.GT, exp.LT, exp.GTE, exp.LTE)):
        operador = {"GT": ">", "LT": "<", "GTE": ">=", "LTE": "<="}[type(no).__name__]
        esquerda = _expressao_normalizada(no.this, aliases)
        direita = _expressao_normalizada(no.expression, aliases)
        # `a > b` e `b < a` são a mesma condição escrita ao contrário. Ordenar os
        # lados e inverter o operador quando a troca ocorre dá uma forma única,
        # sem a qual a variação de escrita seria lida como filtro diferente.
        if esquerda > direita:
            esquerda, direita = direita, esquerda
            operador = _INVERSO.get(operador, operador)
        return f"{esquerda} {operador} {direita}"

    return _expressao_normalizada(no, aliases)


def _agregacoes(arvore: exp.Expression, aliases: Dict[str, str]) -> Set[str]:
    """Funções de agregação com o argumento normalizado."""
    nomes = (exp.Count, exp.Sum, exp.Avg, exp.Min, exp.Max)
    agregacoes: Set[str] = set()

    for no in arvore.walk():
        if isinstance(no, nomes):
            argumento = no.this
            texto = (
                _expressao_normalizada(argumento, aliases) if argumento is not None else ""
            )
            agregacoes.add(f"{type(no).__name__.lower()}({texto})")

    return agregacoes


def _agrupamentos(arvore: exp.Expression, aliases: Dict[str, str]) -> Set[str]:
    agrupamentos: Set[str] = set()
    for grupo in arvore.find_all(exp.Group):
        for item in grupo.expressions:
            agrupamentos.add(_expressao_normalizada(item, aliases))
    return agrupamentos


def _projecao(arvore: exp.Expression, aliases: Dict[str, str]) -> List[str]:
    """Expressões do SELECT, em ordem.

    A ordem é preservada porque o resultado é comparado linha a linha: projetar
    as mesmas colunas em ordem diferente produz tuplas diferentes, e a consulta
    falha na Execution Accuracy. Tratar isso como diferença de projeção é o que
    descreve o que aconteceu.
    """
    if not isinstance(arvore, exp.Select):
        return []

    projecao: List[str] = []
    for item in arvore.expressions:
        projecao.append(_expressao_normalizada(item, aliases))
    return projecao
