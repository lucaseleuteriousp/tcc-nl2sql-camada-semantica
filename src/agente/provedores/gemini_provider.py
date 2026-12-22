"""Provedor Google Gemini (API REST).

A coleta foi feita com o `gemini-3.8-flash`, definido em `config/settings.py`. A
chave de acesso vem da variável `GEMINI_API_KEY`, no `.env`.

Usa a API REST diretamente (via `httpx`, já presente no ambiente) em vez do SDK
oficial. O motivo é de reprodutibilidade, não de preferência: o experimento mede
tokens e iterações, então o corpo da requisição e os campos de consumo precisam
ser explícitos e auditáveis. O SDK acrescentaria uma dependência cuja versão
passaria a integrar o registro de reprodutibilidade, sem ganho para o que o
experimento mede.

Sobre tokens de raciocínio: os modelos Gemini podem gastar tokens de
"pensamento" antes de responder, e a cobrança os inclui na saída. Como o
experimento compara custo entre cenários, o consumo precisa ser lido do total
efetivamente cobrado, e não apenas dos tokens do candidato. Ver `_extrair_uso`.
"""

from __future__ import annotations

import os
import time
from typing import Any, Dict, List, Optional, Tuple

import httpx

from config.settings import (
    LLM_MAX_TOKENS,
    LLM_MODEL,
    LLM_TEMPERATURE,
    LLM_THINKING_BUDGET,
)

from .base import (
    ErroProvedor,
    Mensagem,
    ProvedorLLM,
    RespostaLLM,
)
from .http_retry import postar_com_retry

URL_BASE = "https://generativelanguage.googleapis.com/v1beta/models"

# O T1 envia mais de 40 mil caracteres de contexto e o modelo pode gastar tempo com
# tokens de raciocínio; o limite padrão do httpx (5s) é curto demais.
TIMEOUT_S = 180.0


class ProvedorGemini(ProvedorLLM):
    """Chama o endpoint `generateContent` da Gemini API.

    O cliente HTTP é criado sob demanda e reaproveitado entre chamadas: abrir
    conexão por requisição adicionaria latência à métrica de tempo, que é uma
    das medidas do experimento.
    """

    nome = "gemini"

    def __init__(
        self,
        modelo: Optional[str] = None,
        api_key: Optional[str] = None,
    ) -> None:
        self.modelo = modelo or LLM_MODEL
        # `GEMINI_API_KEY` é o nome usado pela documentação; `GOOGLE_API_KEY` é
        # aceito porque é o que o SDK oficial procura por padrão.
        self._api_key = (
            api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        )
        self._cliente: Optional[httpx.Client] = None

    def _obter_cliente(self) -> httpx.Client:
        if self._cliente is None:
            if not self._api_key:
                raise ErroProvedor(
                    "GEMINI_API_KEY nao definida. Crie uma chave em "
                    "https://aistudio.google.com/apikey e preencha no .env."
                )
            self._cliente = httpx.Client(timeout=TIMEOUT_S)
        return self._cliente

    def gerar(
        self,
        sistema: str,
        mensagens: List[Mensagem],
        temperatura: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> RespostaLLM:
        cliente = self._obter_cliente()

        generation_config: Dict[str, Any] = {
            "temperature": LLM_TEMPERATURE if temperatura is None else temperatura,
            "maxOutputTokens": max_tokens or LLM_MAX_TOKENS,
        }
        # Omitir o campo é diferente de enviá-lo zerado: a omissão deixa o
        # provedor usar o padrão dele (raciocínio ativo), o que multiplicaria a
        # latência e os tokens de saída. Só é omitido quando configurado assim.
        if LLM_THINKING_BUDGET is not None:
            generation_config["thinkingConfig"] = {
                "thinkingBudget": LLM_THINKING_BUDGET
            }

        # A API não usa o papel "assistant": o turno do modelo é "model".
        corpo: Dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": sistema}]},
            "contents": [
                {
                    "role": "model" if m.papel == "assistant" else "user",
                    "parts": [{"text": m.conteudo}],
                }
                for m in mensagens
            ],
            "generationConfig": generation_config,
        }

        url = f"{URL_BASE}/{self.modelo}:generateContent"

        dados, latencia_ms, tentativas = postar_com_retry(
            cliente, url, {"x-goog-api-key": self._api_key}, corpo
        )

        bloqueio = _motivo_bloqueio(dados)
        if bloqueio:
            raise ErroProvedor(f"Resposta bloqueada pela API: {bloqueio}")

        tokens_in, tokens_out = _extrair_uso(dados)

        return RespostaLLM(
            texto=_extrair_texto(dados),
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            latencia_ms=latencia_ms,
            modelo=dados.get("modelVersion") or self.modelo,
            stop_reason=_extrair_finish_reason(dados),
            # Guarda o consumo bruto: é o que permite conferir, depois da
            # coleta, se `_extrair_uso` somou os campos corretos. `tentativas`
            # é registrado à parte porque uma execução que precisou de repetição
            # não é comparável a uma que passou de primeira.
            bruto={
                "usageMetadata": dados.get("usageMetadata") or {},
                "tentativas": tentativas,
            },
        )

    def identificacao(self) -> str:
        return f"{self.nome}:{self.modelo}"


def _extrair_texto(dados: Dict[str, Any]) -> str:
    """Concatena os blocos de texto dos candidatos.

    Partes marcadas como `thought` são descartadas: são o rascunho de raciocínio
    do modelo, não a resposta. Incluí-las contaminaria a extração de SQL, que
    procura a consulta no texto devolvido.
    """
    partes: List[str] = []
    for candidato in dados.get("candidates") or []:
        conteudo = candidato.get("content") or {}
        for parte in conteudo.get("parts") or []:
            if parte.get("thought"):
                continue
            texto = parte.get("text")
            if texto:
                partes.append(texto)
    return "".join(partes)


def _extrair_uso(dados: Dict[str, Any]) -> Tuple[int, int]:
    """Lê o consumo de tokens do campo `usageMetadata`.

    A saída é preferencialmente derivada de `totalTokenCount - promptTokenCount`
    em vez de `candidatesTokenCount`, porque a cobrança inclui os tokens de
    raciocínio e o total é o único campo que comprovadamente os agrega. Quando o
    total não vem, cai para `candidatesTokenCount` somado a `thoughtsTokenCount`,
    que é a melhor aproximação disponível sem ele.
    """
    uso = dados.get("usageMetadata") or {}

    entrada = int(uso.get("promptTokenCount") or 0)

    total = uso.get("totalTokenCount")
    if isinstance(total, int) and total >= entrada:
        saida = total - entrada
    else:
        saida = int(uso.get("candidatesTokenCount") or 0) + int(
            uso.get("thoughtsTokenCount") or 0
        )

    return entrada, saida


def _extrair_finish_reason(dados: Dict[str, Any]) -> Optional[str]:
    candidatos = dados.get("candidates") or []
    if not candidatos:
        return None
    return candidatos[0].get("finishReason")


def _motivo_bloqueio(dados: Dict[str, Any]) -> Optional[str]:
    """Motivo de bloqueio de conteúdo, quando a API recusa a geração.

    Sem candidatos e com `blockReason` preenchido, a resposta não traz texto. O
    caso é reportado como falha de provedor para que a execução seja descartada
    da análise de acurácia, em vez de contada como erro do agente.
    """
    if dados.get("candidates"):
        return None
    motivo = (dados.get("promptFeedback") or {}).get("blockReason")
    return str(motivo) if motivo else None
