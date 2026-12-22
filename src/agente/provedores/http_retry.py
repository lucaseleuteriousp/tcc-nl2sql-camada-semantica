"""Requisição HTTP com repetição em erros transitórios.

A API devolve 429 e 503 sob carga, e sem repetição essas respostas entram no registro
como falha de provedor e são descartadas da análise — a amostra encolheria por
um problema de infraestrutura alheio ao tratamento experimental.

Uma ressalva importante, aprendida em execução real: repetição não resolve teto
de cota diária. Quando o provedor sinaliza uma espera longa em `Retry-After`, a
repetição é abortada de imediato, porque insistir só consome tempo sem chance de
sucesso — foi o que aconteceu com o teto de 20 requisições/dia do Gemini.
"""

from __future__ import annotations

import time
from typing import Any, Dict, Optional, Tuple

import httpx

from .base import ErroProvedor

TENTATIVAS_MAX = 6
STATUS_TRANSITORIOS = frozenset({429, 500, 502, 503, 504})
ESPERA_MAX_S = 60.0


def postar_com_retry(
    cliente: httpx.Client,
    url: str,
    headers: Dict[str, str],
    corpo: Dict[str, Any],
    *,
    tentativas_max: int = TENTATIVAS_MAX,
    espera_max_s: float = ESPERA_MAX_S,
) -> Tuple[Dict[str, Any], int, int]:
    """Envia a requisição, repetindo em erros transitórios.

    Devolve `(resposta_json, latencia_ms, tentativas)`. A latência reportada é a
    da tentativa bem-sucedida, e não a soma das esperas: as esperas decorrem de
    congestionamento do provedor, não do custo do método em avaliação. O número
    de tentativas acompanha o registro para que a distinção fique auditável.

    Erros não transitórios (modelo inexistente, requisição malformada) são
    levantados de imediato: repetir não os resolveria e só atrasaria o
    diagnóstico.
    """
    ultimo_erro = "sem detalhe"

    for tentativa in range(1, tentativas_max + 1):
        inicio = time.monotonic()
        resposta: Optional[httpx.Response] = None
        espera = min(float(2**tentativa), espera_max_s)  # padrão: exponencial

        try:
            resposta = cliente.post(url, headers=headers, json=corpo)
        except Exception as exc:  # noqa: BLE001 — normalizado para o log
            ultimo_erro = f"falha de rede: {exc}"
        else:
            if resposta.status_code == 200:
                latencia_ms = int((time.monotonic() - inicio) * 1000)
                return resposta.json(), latencia_ms, tentativa

            # O corpo do erro traz o motivo real (modelo inexistente, cota
            # excedida, parâmetro inválido). Sem ele o diagnóstico vira chute.
            ultimo_erro = f"{resposta.status_code}: {resposta.text[:400]}"

            if resposta.status_code not in STATUS_TRANSITORIOS:
                raise ErroProvedor(f"Falha na chamada a API ({ultimo_erro})")

            espera = _espera(tentativa, resposta, espera_max_s)
            if espera is None:
                raise ErroProvedor(
                    "Espera solicitada pelo provedor excede o limite de repetição "
                    f"({espera_max_s:.0f}s), o que indica teto de cota e nao "
                    f"congestionamento momentaneo. Ultimo erro: {ultimo_erro}"
                )

        if tentativa < tentativas_max:
            time.sleep(espera)

    raise ErroProvedor(
        f"Falha na chamada a API apos {tentativas_max} tentativas. "
        f"Ultimo erro: {ultimo_erro}"
    )


def _espera(
    tentativa: int,
    resposta: Optional[httpx.Response] = None,
    espera_max_s: float = ESPERA_MAX_S,
) -> Optional[float]:
    """Segundos de espera antes da próxima tentativa, ou `None` se for longa demais.

    Respeita `Retry-After` quando o provedor o envia, que é o caso típico do 429.
    Um valor acima do teto não é congestionamento momentâneo, e sim sinal de que
    a cota acabou — devolver `None` permite abortar em vez de dormir à toa.
    """
    if resposta is not None:
        cabecalho = resposta.headers.get("retry-after")
        if cabecalho:
            try:
                valor = float(cabecalho)
            except ValueError:
                pass
            else:
                if valor > espera_max_s:
                    return None
                return max(valor, 0.0)

    return min(float(2**tentativa), espera_max_s)
