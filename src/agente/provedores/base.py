"""Contrato comum aos provedores de LLM.

O experimento mede tokens, latência e número de iterações. Por isso a abstração
não devolve apenas texto: devolve também o consumo reportado pelo provedor, que é
o insumo das métricas de custo.

A contagem de tokens vem sempre do campo de uso da resposta da API, nunca de
estimativa local. Estimar tokens invalidaria a métrica de custo, porque o
tokenizador do modelo não é reproduzível fora do provedor.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Mensagem:
    """Uma mensagem do histórico enviado ao modelo."""

    papel: str  # "user" | "assistant"
    conteudo: str


@dataclass
class RespostaLLM:
    """Resposta do modelo com o consumo associado.

    `tokens_in` e `tokens_out` são os valores reportados pelo provedor. Somados
    ao longo das iterações, compõem o custo da execução.
    """

    texto: str
    tokens_in: int
    tokens_out: int
    latencia_ms: int
    modelo: str
    stop_reason: Optional[str] = None
    bruto: Dict[str, Any] = field(default_factory=dict)


class ErroProvedor(RuntimeError):
    """Falha na chamada ao provedor, já com contexto suficiente para o log."""


class ProvedorLLM(ABC):
    """Interface de um provedor de LLM.

    Implementações devem ser sem estado entre chamadas: o histórico é enviado
    integralmente a cada requisição, porque a API é stateless. O provedor não
    mantém memória da conversa.
    """

    nome: str = "base"

    @abstractmethod
    def gerar(
        self,
        sistema: str,
        mensagens: List[Mensagem],
        temperatura: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> RespostaLLM:
        """Envia o histórico e devolve a resposta com o consumo."""

    @abstractmethod
    def identificacao(self) -> str:
        """String que identifica provedor e versão do modelo, para o log.

        Compõe o registro de reprodutibilidade: uma execução sem a identificação
        exata do modelo não é replicável.
        """
