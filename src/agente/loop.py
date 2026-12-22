"""Loop do agente NL2SQL.

O ciclo é: monta contexto -> gera consulta -> executa -> devolve o erro ao modelo
-> repete até o limite. É o padrão iterativo em que raciocínio e ação se
alternam, adotado por reduzir a propagação de erro em relação à geração em passo
único (ver `hep_agents_2025` e `yao_react_2023`).

Duas decisões de fronteira que merecem registro:

1. O agente não vê o gabarito em momento algum. A comparação com a consulta de
   referência ocorre na avaliação, após o loop encerrar.

2. O agente não vê o resultado da consulta, apenas o status de execução. Se o
   resultado entrasse no contexto, o modelo poderia ajustar a consulta até
   produzir o número esperado, e a métrica passaria a medir outra coisa que não
   a capacidade de traduzir a pergunta em SQL.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from config.settings import LLM_MAX_TOKENS, LLM_TEMPERATURE, MAX_ITERACOES

from .contexto import montar_contexto
from .ferramentas.sql import ExecutorSQL, ResultadoExecucao, comparar_resultados
from .prompts import SISTEMA, VERSAO_PROMPT, hash_prompt
from .prompts.usuario import montar_mensagem_correcao, montar_mensagem_usuario
from .provedores.base import ErroProvedor, Mensagem, ProvedorLLM
from .registro import RegistroExecucao, novo_run_id


@dataclass
class ResultadoPergunta:
    """Saída de uma execução completa sobre uma pergunta."""

    registro: RegistroExecucao
    sql_gerado: Optional[str]
    iteracoes: int
    resultado: Optional[ResultadoExecucao]


def extrair_sql(texto: str) -> str:
    """Extrai a consulta SQL da resposta do modelo.

    O prompt pede a consulta sem delimitadores, mas modelos eventualmente
    envolvem a resposta em bloco de código ou acrescentam uma frase. A limpeza
    evita perder uma resposta correta por causa de formatação — o que
    introduziria ruído na métrica de acurácia.

    A extração é conservadora: se houver bloco de código, usa o conteúdo dele;
    caso contrário, descarta linhas de texto que não pareçam SQL.
    """
    if not texto:
        return ""

    texto = texto.strip()

    if "```" in texto:
        partes = texto.split("```")
        # As partes ímpares são o interior dos blocos. O primeiro bloco após o
        # texto introdutório costuma conter a consulta; pode vir com a
        # linguagem declarada na primeira linha (```sql).
        if len(partes) >= 3:
            bloco = partes[1].strip()
            if "\n" in bloco:
                primeira, resto = bloco.split("\n", 1)
                if primeira.strip().lower() in ("sql", "sqlite", "mysql", "postgresql"):
                    bloco = resto.strip()
            return bloco.strip()

    # Sem bloco de código: remove um eventual prefixo em linguagem natural,
    # mantendo a partir da primeira linha que parece SQL. Se nenhuma linha
    # parecer SQL, devolve o texto como veio — a avaliação decidirá.
    linhas = [l for l in texto.splitlines()]
    inicio = None
    for i, linha in enumerate(linhas):
        alvo = linha.strip().lower()
        if alvo.startswith(("select", "with", "insert", "update", "delete", "pragma")):
            inicio = i
            break

    if inicio is None:
        return texto.strip()

    # Corta o final a partir da primeira linha que claramente não é SQL.
    fim = len(linhas)
    for i in range(inicio + 1, len(linhas)):
        alvo = linhas[i].strip()
        if alvo and not alvo.startswith(("--", "/*")) and _parece_prosa(alvo):
            fim = i
            break

    return "\n".join(linhas[inicio:fim]).strip().rstrip(";").strip()


def _parece_prosa(linha: str) -> bool:
    """Heurística para detectar texto explicativo após a consulta.

    Uma linha que termina em ponto e contém espaços e palavras comuns de
    linguagem natural, sem pontuação de SQL, é provavelmente prosa.
    """
    if not linha.endswith((".", "!", "?")):
        return False
    if any(c in linha for c in "(),=<>*'\"`"):
        return False
    return linha.lower().startswith(
        ("this ", "the ", "note", "explanation", "essa", "esta", "observe", "nota")
    )


def executar_pergunta(
    pergunta: Dict[str, Any],
    cenario: str,
    provedor: ProvedorLLM,
    executor: ExecutorSQL,
    max_iteracoes: int = MAX_ITERACOES,
    repeticao: int = 1,
    temperatura: float = LLM_TEMPERATURE,
    max_tokens: int = LLM_MAX_TOKENS,
) -> ResultadoPergunta:
    """Executa o loop completo sobre uma pergunta, em um cenário.

    Args:
        pergunta: registro da bateria (campos `question_id`, `db_id`,
            `pergunta`, `sql_gabarito`, `dificuldade`, `evidence_bird`).
        cenario: `T0` ou `T1`.
        provedor: provedor de LLM já instanciado.
        executor: executor SQL do domínio da pergunta.
        max_iteracoes: limite de tentativas de geração.
        repeticao: índice da repetição, quando a pergunta roda mais de uma vez.

    Returns:
        O registro preenchido e os artefatos necessários à avaliação.
    """
    dominio = pergunta["db_id"]
    contexto = montar_contexto(
        dominio=dominio,
        cenario=cenario,
        evidence=pergunta.get("evidence_bird") if pergunta.get("usar_evidence") else None,
    )

    registro = RegistroExecucao(
        run_id=novo_run_id(),
        question_id=pergunta["question_id"],
        db_id=dominio,
        dificuldade=pergunta.get("dificuldade"),
        cenario=cenario,
        contexto_hash=contexto.hash_conteudo,
        camada_versao=contexto.versao_camada,
        modelo=provedor.identificacao(),
        temperatura=temperatura,
        max_tokens=max_tokens,
        prompt_versao=VERSAO_PROMPT,
        prompt_hash=hash_prompt(),
        sql_gabarito=pergunta.get("sql_gabarito"),
        repeticao=repeticao,
    )

    mensagens: List[Mensagem] = [
        Mensagem("user", montar_mensagem_usuario(contexto.texto, pergunta["pergunta"]))
    ]

    sql_atual: Optional[str] = None
    resultado: Optional[ResultadoExecucao] = None
    inicio = time.monotonic()

    for tentativa in range(1, max_iteracoes + 1):
        registro.iteracoes = tentativa

        try:
            resposta = provedor.gerar(
                sistema=SISTEMA,
                mensagens=mensagens,
                temperatura=temperatura,
                max_tokens=max_tokens,
            )
        except ErroProvedor as exc:
            # Falha de infraestrutura não é falha do agente: o registro guarda o
            # motivo em campo próprio para que a execução possa ser repetida sem
            # contaminar a análise de acurácia.
            registro.erro_provedor = str(exc)
            registro.status_execucao = "erro_provedor"
            break

        registro.tokens_in += resposta.tokens_in
        registro.tokens_out += resposta.tokens_out

        sql_atual = extrair_sql(resposta.texto)
        if not sql_atual:
            registro.status_execucao = "sem_sql"
            break

        resultado = executor.executar(sql_atual)

        if resultado.sucesso:
            registro.status_execucao = "ok"
            break

        # Falhou: devolve o erro ao modelo e tenta de novo, enquanto houver
        # orçamento de iterações.
        registro.status_execucao = "erro"
        registro.erro = resultado.erro
        mensagens.append(Mensagem("assistant", resposta.texto))
        mensagens.append(Mensagem("user", montar_mensagem_correcao(resultado.erro or "")))

    registro.latencia_ms = int((time.monotonic() - inicio) * 1000)
    registro.sql_gerado = sql_atual
    registro.resultado_hash = resultado.assinatura if resultado else None

    # `acerto = None` significa "não avaliável" e é o critério de descarte na
    # análise. Só a falha de provedor se qualifica: a chamada não chegou ao
    # modelo, então o resultado não informa sobre a hipótese. Qualquer outro
    # desfecho — erro de execução, ausência de SQL, esgotamento de iterações —
    # é falha do agente e entra na conta como não-acerto.
    #
    # O padrão é fixado aqui, e não apenas em `executar_com_gabarito`, para que
    # um caminho que esqueça de executar o gabarito produza não-acerto em vez de
    # descarte silencioso.
    if not registro.erro_provedor:
        registro.acerto = False

    return ResultadoPergunta(
        registro=registro,
        sql_gerado=sql_atual,
        iteracoes=registro.iteracoes,
        resultado=resultado,
    )


def executar_com_gabarito(
    pergunta: Dict[str, Any],
    resultado_pergunta: ResultadoPergunta,
    executor: ExecutorSQL,
) -> None:
    """Executa o gabarito e preenche os campos de acerto no registro.

    A separação em função própria é deliberada: mantém a execução do gabarito
    fora do loop do agente, garantindo que a consulta de referência nunca entre
    no contexto do modelo.
    """
    registro = resultado_pergunta.registro

    # Falha de provedor não é avaliável e deve permanecer descartada. `loop.py`
    # já fixou `acerto = None` para esse caso, e sobrescrevê-lo aqui contaria uma
    # execução que nunca chegou ao modelo como erro do agente — inflando a taxa
    # de erro e mascarando a perda de amostra.
    if registro.erro_provedor:
        return

    gabarito = pergunta.get("sql_gabarito")
    if not gabarito:
        return

    resultado_gabarito = executor.executar(gabarito)
    registro.resultado_gabarito_hash = resultado_gabarito.assinatura

    if resultado_pergunta.resultado is None:
        registro.acerto = False
        return

    registro.acerto = comparar_resultados(resultado_pergunta.resultado, resultado_gabarito)
