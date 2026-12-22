"""Provedor de LLM usado no experimento."""

from .base import ErroProvedor, Mensagem, ProvedorLLM, RespostaLLM

__all__ = ["ProvedorLLM", "RespostaLLM", "Mensagem", "ErroProvedor", "criar_provedor"]


def criar_provedor() -> ProvedorLLM:
    """Cria o provedor. O import é tardio para que a camada semântica e a
    análise possam ser usadas sem `httpx` instalado."""
    from .gemini_provider import ProvedorGemini

    return ProvedorGemini()
