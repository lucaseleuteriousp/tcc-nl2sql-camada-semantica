"""Prompts versionados do agente.

O prompt é parte do tratamento experimental: alterá-lo altera o experimento.
Por isso ele é versionado em `VERSAO_PROMPT` e o valor entra no log de cada
execução, junto ao hash do texto. Duas coletas com versões de prompt diferentes
não são comparáveis, e o registro existe para que isso nunca passe despercebido.
"""

from __future__ import annotations

import hashlib

from .sistema import SISTEMA
from .usuario import montar_mensagem_usuario

# Sobe a cada alteração que possa mudar o comportamento do modelo. Alterações de
# formatação que não mudam a semântica não exigem nova versão, mas exigem revisão
# do hash registrado nos resultados já coletados.
VERSAO_PROMPT = "v1"


def hash_prompt() -> str:
    """Hash estável do conteúdo dos prompts, para o registro de reprodutibilidade."""
    conteudo = SISTEMA
    return hashlib.sha256(conteudo.encode("utf-8")).hexdigest()[:16]


__all__ = ["SISTEMA", "VERSAO_PROMPT", "hash_prompt", "montar_mensagem_usuario"]
