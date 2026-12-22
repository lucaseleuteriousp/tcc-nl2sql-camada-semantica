"""Agente NL2SQL do experimento.

Ponto de entrada do pacote. O fluxo completo de uma execução está em
`executar_bateria`, no módulo `runner`.
"""

from .loop import ResultadoPergunta, executar_com_gabarito, executar_pergunta

__all__ = ["ResultadoPergunta", "executar_pergunta", "executar_com_gabarito"]
