"""Cálculo das métricas do experimento.

Lê os registros JSONL gravados pelo agente e produz as três dimensões de
avaliação: acurácia, alucinação e custo. Nenhuma métrica é calculada a partir do
estado em memória do agente — a fonte é sempre o arquivo de registros, para que
a análise seja reproduzível sem reexecutar o experimento.
"""

from __future__ import annotations

import json
import statistics
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence


# --- Preços por milhão de tokens (USD) ---
# Preço de tabela do modelo na janela de coleta (outubro de 2026). Fixado no código
# porque alterá-lo mudaria o custo reportado de uma coleta já realizada.
PRECOS: Dict[str, Dict[str, float]] = {
    "gemini-3.8-flash": {"in": 0.75, "out": 3.75},
}

# Categorias da taxonomia de erro semântico (nl2sqlbench_2026), usadas na
# classificação qualitativa dos casos de IR.
CATEGORIAS_ERRO = [
    "wrong_join_path",
    "predicate_misalignment",
    "aggregation_mismatch",
    "projection_omission",
]


def normalizar_modelo(modelo: str) -> str:
    """Remove o prefixo de provedor da identificação do modelo.

    O campo `modelo` do registro vem de `ProvedorLLM.identificacao()`, que
    devolve `<provedor>:<modelo>` (ex.: `gemini:gemini-3.8-flash`).
    A tabela de preços indexa pelo id do modelo, sem provedor — comparar as duas
    formas diretamente não casa, e o preço sai zerado.
    """
    return modelo.split(":", 1)[1] if ":" in modelo else modelo


def preco_de(modelo: str) -> Dict[str, float]:
    """Preço do modelo por milhão de tokens.

    Devolve zero quando o modelo não está na tabela, em vez de levantar erro: uma
    coleta não deve ser interrompida por uma tabela desatualizada. Como um custo
    zerado é indistinguível de um zero legítimo no relatório, use
    `modelos_sem_preco` para identificar a condição e avisar o usuário.
    """
    nome = normalizar_modelo(modelo)
    if nome in PRECOS:
        return PRECOS[nome]
    # Cobre variantes com sufixo de data ou de versão (ex.: um id com snapshot
    # posterior ao registrado na tabela).
    for chave, valor in PRECOS.items():
        if nome.startswith(chave):
            return valor
    return {"in": 0.0, "out": 0.0}


def modelos_sem_preco(registros: Iterable[Dict[str, Any]]) -> List[str]:
    """Modelos presentes nos registros que não constam da tabela de preços.

    Existe para que o custo zerado por tabela desatualizada não passe por custo
    zero legítimo. O relatório usa esta lista para emitir aviso explícito.
    """
    modelos = {r.get("modelo", "") for r in registros if r.get("modelo")}
    return sorted(m for m in modelos if preco_de(m) == {"in": 0.0, "out": 0.0})


def calcular_custo(tokens_in: int, tokens_out: int, modelo: str) -> float:
    """Custo monetário de uma execução, a partir da contagem reportada pela API."""
    preco = preco_de(modelo)
    return (tokens_in * preco["in"] + tokens_out * preco["out"]) / 1_000_000


def carregar_registros(caminhos: Sequence[Path]) -> List[Dict[str, Any]]:
    """Lê e concatena registros de um ou mais arquivos JSONL.

    Execuções com falha de provedor são descartadas da análise de acurácia: a
    chamada não chegou ao modelo, então o resultado não informa sobre a hipótese.
    Elas permanecem contabilizadas à parte, em `descartadas`.
    """
    registros: List[Dict[str, Any]] = []
    for caminho in caminhos:
        caminho = Path(caminho)
        if not caminho.exists():
            raise FileNotFoundError(f"Arquivo de resultados nao encontrado: {caminho}")
        with open(caminho, encoding="utf-8") as f:
            for linha in f:
                if linha.strip():
                    registros.append(json.loads(linha))
    return registros


@dataclass
class CustoAgregado:
    """Custo de um conjunto de execuções.

    A mediana acompanha a média porque o consumo de tokens em tarefas de agente
    apresenta variabilidade expressiva entre execuções da mesma tarefa
    (`bai_2026`). Reportar só a média esconderia essa dispersão.
    """

    tokens_in: int = 0
    tokens_out: int = 0
    iteracoes: float = 0.0
    latencia_ms_media: float = 0.0
    custo_usd: float = 0.0
    latencia_ms_mediana: float = 0.0
    tokens_mediana: float = 0.0
    n: int = 0

    def tokens_totais(self) -> int:
        return self.tokens_in + self.tokens_out


@dataclass
class ResultadoAgregado:
    """Resultado consolidado de um cenário (ou de um estrato dentro dele)."""

    cenario: str
    n: int = 0
    n_executadas: int = 0  # exclui falhas de provedor
    acertos: int = 0
    ex: float = 0.0
    cr: float = 0.0
    ir: float = 0.0
    er: float = 0.0
    descartadas: int = 0
    custo: CustoAgregado = field(default_factory=CustoAgregado)
    distribuicao_erros: Dict[str, int] = field(default_factory=dict)
    n_acertos_sem_erro_anterior: int = 0

    def para_dicionario(self) -> Dict[str, Any]:
        return {
            "cenario": self.cenario,
            "n": self.n,
            "n_executadas": self.n_executadas,
            "descartadas": self.descartadas,
            "acertos": self.acertos,
            "ex": round(self.ex, 4),
            "cr": round(self.cr, 4),
            "ir": round(self.ir, 4),
            "er": round(self.er, 4),
            "tokens_in": self.custo.tokens_in,
            "tokens_out": self.custo.tokens_out,
            "iteracoes_media": round(self.custo.iteracoes, 3),
            "latencia_ms_media": round(self.custo.latencia_ms_media, 1),
            "latencia_ms_mediana": round(self.custo.latencia_ms_mediana, 1),
            "tokens_mediana": round(self.custo.tokens_mediana, 1),
            "custo_usd": round(self.custo.custo_usd, 6),
            "distribuicao_erros": self.distribuicao_erros,
        }


def execution_accuracy(registros: Iterable[Dict[str, Any]]) -> float:
    """Execution Accuracy: proporção de acertos entre as execuções válidas.

    Execuções sem veredito (falha de provedor) são excluídas do denominador. A
    exclusão é reportada separadamente por `agregar`, para que a perda de amostra
    fique visível.
    """
    validos = [r for r in registros if r.get("acerto") is not None]
    if not validos:
        return 0.0
    return sum(1 for r in validos if r["acerto"]) / len(validos)


def particao_cr_ir_er(registros: Iterable[Dict[str, Any]]) -> Dict[str, float]:
    """Partição mutamente exclusiva e exaustiva das execuções (CR + IR + ER = 1).

    - **CR** (Correct Rate): resultado idêntico ao da consulta de referência.
    - **IR** (Incorrect Rate): executou sem erro, mas o resultado difere. É aqui
      que se manifesta a alucinação na definição adotada pelo trabalho.
    - **ER** (Error Rate): falhou na execução (sintaxe, tabela inexistente).

    A distinção entre IR e ER importa porque são falhas de naturezas diferentes:
    ER é detectável pelo próprio motor e corrigível no ciclo do agente; IR passa
    pela execução sem sinal de alarme e é o risco característico do uso de LLM.
    """
    validos = [r for r in registros if r.get("acerto") is not None]
    n = len(validos)
    if n == 0:
        return {"CR": 0.0, "IR": 0.0, "ER": 0.0}

    cr = sum(1 for r in validos if r["acerto"]) / n
    er = sum(
        1 for r in validos if not r["acerto"] and r.get("status_execucao") == "erro"
    ) / n
    ir = sum(
        1
        for r in validos
        if not r["acerto"] and r.get("status_execucao") != "erro"
    ) / n

    return {"CR": cr, "IR": ir, "ER": er}


def distribuicao_categorias(registros: Iterable[Dict[str, Any]]) -> Dict[str, int]:
    """Contagem dos casos de IR por categoria da taxonomia de erro semântico."""
    contagem = Counter(
        r["categoria_erro"]
        for r in registros
        if r.get("categoria_erro") in CATEGORIAS_ERRO
    )
    return dict(contagem)


def agregar(
    registros: Sequence[Dict[str, Any]],
    cenario: Optional[str] = None,
) -> ResultadoAgregado:
    """Consolida os registros de um cenário nas três dimensões de avaliação."""
    recorte = [r for r in registros if cenario is None or r.get("cenario") == cenario]

    descartadas = [r for r in recorte if r.get("acerto") is None]
    validos = [r for r in recorte if r.get("acerto") is not None]

    resultado = ResultadoAgregado(
        cenario=cenario or "todos",
        n=len(recorte),
        n_executadas=len(validos),
        descartadas=len(descartadas),
    )

    if validos:
        resultado.acertos = sum(1 for r in validos if r["acerto"])
        resultado.ex = execution_accuracy(validos)

        particao = particao_cr_ir_er(validos)
        resultado.cr = particao["CR"]
        resultado.ir = particao["IR"]
        resultado.er = particao["ER"]

        resultado.distribuicao_erros = distribuicao_categorias(validos)

    tokens = [r.get("tokens_in", 0) + r.get("tokens_out", 0) for r in recorte]
    latencias = [r.get("latencia_ms", 0) for r in recorte]
    iteracoes = [r.get("iteracoes", 0) for r in recorte]

    resultado.custo = CustoAgregado(
        tokens_in=sum(r.get("tokens_in", 0) for r in recorte),
        tokens_out=sum(r.get("tokens_out", 0) for r in recorte),
        iteracoes=statistics.fmean(iteracoes) if iteracoes else 0.0,
        latencia_ms_media=statistics.fmean(latencias) if latencias else 0.0,
        latencia_ms_mediana=statistics.median(latencias) if latencias else 0.0,
        tokens_mediana=statistics.median(tokens) if tokens else 0.0,
        custo_usd=sum(
            calcular_custo(
                r.get("tokens_in", 0), r.get("tokens_out", 0), r.get("modelo", "")
            )
            for r in recorte
        ),
        n=len(recorte),
    )

    return resultado


def comparar_cenarios(
    registros: Sequence[Dict[str, Any]],
) -> Dict[str, ResultadoAgregado]:
    """Agrega por cenário e devolve em um dicionário indexado pelo nome."""
    cenarios = sorted({r.get("cenario") for r in registros if r.get("cenario")})
    return {c: agregar(registros, c) for c in cenarios}


def comparacao_pareada(
    registros: Sequence[Dict[str, Any]],
) -> Dict[str, int]:
    """Compara os cenários pergunta a pergunta, agregando as repetições.

    Cada pergunta é submetida às duas condições, então o pareamento elimina a
    variância entre perguntas (dificuldade, domínio) da comparação. O que
    interessa não é a média de cada cenário isoladamente, mas em quantas
    perguntas o resultado mudou — e em que direção.

    A unidade comparada é a **taxa de sucesso da pergunta** em cada cenário, e
    não o desfecho de uma repetição isolada. Comparar uma só descartaria as
    demais e faria o veredito depender de qual repetição foi processada por
    último: como a resposta do modelo não é determinística, duas execuções da
    mesma pergunta podem divergir, e o pareamento mudaria conforme a ordem.

    Returns:
        Contagens de perguntas em cada desfecho. `empate` reúne os casos de
        taxas iguais sem serem ambas 0 ou ambas 1 — situação que só existe
        quando há mais de uma repetição por pergunta.
    """
    taxas: Dict[Any, Dict[str, List[bool]]] = {}
    for r in registros:
        if r.get("acerto") is None:
            continue
        taxas.setdefault(r.get("question_id"), {}).setdefault(r["cenario"], []).append(
            r["acerto"]
        )

    desfechos = {
        "T0_errou_T1_acertou": 0,
        "T0_acertou_T1_errou": 0,
        "ambos_acertaram": 0,
        "ambos_erraram": 0,
        "empate": 0,
        "incompleto": 0,
    }

    for respostas in taxas.values():
        if "T0" not in respostas or "T1" not in respostas:
            desfechos["incompleto"] += 1
            continue

        t0 = sum(respostas["T0"]) / len(respostas["T0"])
        t1 = sum(respostas["T1"]) / len(respostas["T1"])

        if t1 > t0:
            desfechos["T0_errou_T1_acertou"] += 1
        elif t0 > t1:
            desfechos["T0_acertou_T1_errou"] += 1
        elif t0 == 1.0:
            desfechos["ambos_acertaram"] += 1
        elif t0 == 0.0:
            desfechos["ambos_erraram"] += 1
        else:
            desfechos["empate"] += 1

    return desfechos


def taxa_media_por_cenario(
    registros: Sequence[Dict[str, Any]],
) -> Dict[str, float]:
    """Taxa média de sucesso por cenário, tendo a pergunta como unidade.

    Difere da EX agregada, que pondera por execução. Aqui cada pergunta pesa
    igual, o que importa quando o número de repetições varia entre perguntas —
    do contrário, uma pergunta com mais repetições válidas que as demais
    deslocaria a média.
    """
    taxas: Dict[Any, Dict[str, List[bool]]] = {}
    for r in registros:
        if r.get("acerto") is None:
            continue
        taxas.setdefault(r.get("question_id"), {}).setdefault(r["cenario"], []).append(
            r["acerto"]
        )

    cenarios = sorted({c for d in taxas.values() for c in d})
    medias: Dict[str, float] = {}
    for cenario in cenarios:
        por_pergunta = [
            sum(d[cenario]) / len(d[cenario]) for d in taxas.values() if d.get(cenario)
        ]
        medias[cenario] = (
            sum(por_pergunta) / len(por_pergunta) if por_pergunta else 0.0
        )
    return medias


def por_dificuldade(
    registros: Sequence[Dict[str, Any]],
) -> Dict[str, Dict[str, ResultadoAgregado]]:
    """EX e custo por estrato de dificuldade, dentro de cada cenário.

    A estratificação verifica a hipótese de que o efeito da camada semântica é
    mais pronunciado em consultas de maior complexidade.
    """
    resultado: Dict[str, Dict[str, ResultadoAgregado]] = {}
    dificuldades = sorted({r.get("dificuldade") for r in registros if r.get("dificuldade")})
    cenarios = sorted({r.get("cenario") for r in registros if r.get("cenario")})

    for dificuldade in dificuldades:
        resultado[dificuldade] = {}
        for cenario in cenarios:
            recorte = [
                r
                for r in registros
                if r.get("dificuldade") == dificuldade and r.get("cenario") == cenario
            ]
            resultado[dificuldade][cenario] = agregar(recorte, cenario)

    return resultado
