"""Avaliação dos resultados do experimento.

Métricas implementadas:

- **Execution Accuracy (EX)** — proporção de perguntas cujo resultado executado
  coincide com o da consulta de referência (`metricas.execution_accuracy`).
- **Partição CR / IR / ER** — classificação mutuamente exclusiva e exaustiva de
  cada execução, em que IR é a manifestação operacional da alucinação
  (`metricas.particao_cr_ir_er`).
- **Custo** — tokens, iterações, latência e valor monetário (`metricas.custo`).

A análise é pareada por pergunta, uma vez que cada pergunta é submetida aos dois
cenários. Comparar médias agregadas sem pareamento perderia a informação de que
as mesmas perguntas foram submetidas às duas condições.
"""

from .metricas import (
    CustoAgregado,
    ResultadoAgregado,
    agregar,
    carregar_registros,
    execution_accuracy,
    modelos_sem_preco,
    particao_cr_ir_er,
)

__all__ = [
    "ResultadoAgregado",
    "CustoAgregado",
    "carregar_registros",
    "execution_accuracy",
    "particao_cr_ir_er",
    "modelos_sem_preco",
    "agregar",
]
