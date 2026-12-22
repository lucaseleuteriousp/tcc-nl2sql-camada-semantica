"""Montagem da mensagem do usuário.

O contexto de documentação e a pergunta vão na mesma mensagem, nessa ordem: a
documentação é o material de referência, e a pergunta é o que se pede a partir
dele. Inverter a ordem piora a aderência do modelo ao contexto fornecido.

Nota de custo: a documentação é reenviada a cada iteração do ciclo de correção.
Isso é intencional — o cache de prompt do provedor reaproveita o prefixo estável,
então o custo marginal da repetição é baixo, e manter o contexto presente em
todas as tentativas evita que o modelo perca a referência ao corrigir um erro.
"""

from __future__ import annotations


def montar_mensagem_usuario(contexto: str, pergunta: str) -> str:
    """Compõe a mensagem inicial de uma execução."""
    return (
        "## Documentação do banco\n\n"
        f"{contexto.strip()}\n\n"
        "---\n\n"
        "## Pergunta\n\n"
        f"{pergunta.strip()}\n\n"
        "---\n\n"
        "Escreva a consulta SQL que responde à pergunta."
    )


def montar_mensagem_correcao(erro: str) -> str:
    """Compõe a mensagem de devolução de erro do motor.

    A mensagem do motor entra literalmente, sem paráfrase: ela contém o detalhe
    técnico (nome de coluna inexistente, erro de sintaxe) de que o modelo
    precisa para corrigir. Reescrevê-la perderia essa informação.
    """
    return (
        "A consulta anterior falhou ao ser executada. Mensagem do banco de dados:\n\n"
        f"{erro.strip()}\n\n"
        "Corrija o problema e escreva a consulta completa novamente."
    )
