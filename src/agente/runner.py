"""Orquestração da bateria.

Executa a bateria de perguntas nos dois cenários, com o mesmo agente, o mesmo
modelo e os mesmos parâmetros. A ordem de execução é alternada entre os cenários
para reduzir o efeito de variações de disponibilidade ou latência do provedor ao
longo da janela de coleta.

O custo por chamada de modelo é o principal recurso consumido pelo experimento,
razão pela qual a execução de um piloto reduzido antes da coleta completa é etapa
deliberada do protocolo.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

from config.settings import LLM_MAX_TOKENS, LLM_TEMPERATURE, MAX_ITERACOES, PERGUNTAS

from .ferramentas.sql import ExecutorSQL
from .loop import ResultadoPergunta, executar_com_gabarito, executar_pergunta
from .provedores import criar_provedor
from .provedores.base import ProvedorLLM
from .registro import GravadorResultados


def carregar_bateria(caminho: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Carrega a bateria de perguntas do disco."""
    caminho = Path(caminho) if caminho else PERGUNTAS / "completa_195.json"
    if not caminho.exists():
        raise FileNotFoundError(f"Bateria nao encontrada: {caminho}")
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def executar_bateria(
    perguntas: Sequence[Dict[str, Any]],
    cenarios: Iterable[str] = ("T0", "T1"),
    provedor: Optional[ProvedorLLM] = None,
    gravador: Optional[GravadorResultados] = None,
    repeticao: int = 1,
    max_iteracoes: int = MAX_ITERACOES,
    temperatura: float = LLM_TEMPERATURE,
    max_tokens: int = LLM_MAX_TOKENS,
    max_perguntas: Optional[int] = None,
    verboso: bool = True,
) -> List[ResultadoPergunta]:
    """Executa a bateria nos cenários indicados.

    Args:
        perguntas: registros da bateria.
        cenarios: cenários a executar. A ordem entre eles é alternada por
            pergunta, não executada em bloco.
        provedor: provedor já instanciado; criado a partir do ambiente se omitido.
        gravador: gravador de resultados; criado com carimbo de tempo se omitido.
        max_perguntas: limita a bateria, para execução de fumaça.
        verboso: imprime o progresso no terminal.

    Returns:
        A lista de resultados, na ordem em que foram executados.
    """
    provedor = provedor or criar_provedor()
    gravador = gravador or GravadorResultados()

    recorte = list(perguntas)[:max_perguntas] if max_perguntas else list(perguntas)
    executores: Dict[str, ExecutorSQL] = {}
    resultados: List[ResultadoPergunta] = []

    try:
        for i, pergunta in enumerate(recorte, start=1):
            dominio = pergunta["db_id"]
            if dominio not in executores:
                executores[dominio] = ExecutorSQL(dominio)
            executor = executores[dominio]

            # A ordem dos cenários alterna a cada pergunta. Executar sempre na
            # mesma ordem deixaria o segundo cenário sistematicamente exposto a
            # qualquer degradação do provedor ao longo da janela de coleta — o
            # que, com muitos pares, deixaria de ser ruído e viraria viés.
            #
            # A primeira rodada (2026-10-12) foi executada sem essa alternância.
            # A segunda (2026-10-13), de onde vêm os resultados, já alterna.
            ordem = list(cenarios)
            if i % 2 == 0:
                ordem.reverse()

            for cenario in ordem:
                resultado = executar_pergunta(
                    pergunta=pergunta,
                    cenario=cenario,
                    provedor=provedor,
                    executor=executor,
                    max_iteracoes=max_iteracoes,
                    repeticao=repeticao,
                    temperatura=temperatura,
                    max_tokens=max_tokens,
                )

                # O gabarito é executado fora do loop do agente, depois que ele
                # encerrou. Ver a nota em loop.py.
                executar_com_gabarito(pergunta, resultado, executor)

                gravador.gravar(resultado.registro)
                resultados.append(resultado)

                if verboso:
                    _imprimir_progresso(i, len(recorte), pergunta, resultado)
    finally:
        for executor in executores.values():
            executor.fechar()

    return resultados


def _imprimir_progresso(
    indice: int,
    total: int,
    pergunta: Dict[str, Any],
    resultado: ResultadoPergunta,
) -> None:
    """Imprime uma linha de progresso por execução.

    O custo é acumulado em token e mostrado a cada execução: numa coleta longa, é
    o indicador que permite interromper a tempo se o consumo sair do previsto.
    """
    registro = resultado.registro
    marca = {True: "ACERTO", False: "ERRO", None: "----"}[registro.acerto]
    print(
        f"[{indice:>3}/{total}] q{registro.question_id:<4} {registro.cenario} "
        f"{marca:<7} iter={registro.iteracoes} "
        f"tok={registro.tokens_in + registro.tokens_out:<6} "
        f"{registro.latencia_ms:>6}ms"
        + (f"  ({registro.erro_provedor[:60]})" if registro.erro_provedor else "")
    )
