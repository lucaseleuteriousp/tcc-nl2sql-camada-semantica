"""Execução de SQL contra o banco do domínio.

O agente não escreve o resultado da consulta no contexto — apenas o status de
execução e, em caso de erro, a mensagem devolvida pelo motor. É isso que permite
comparar os cenários pelo critério de acerto, sem que o texto do resultado
influencie o comportamento do modelo.

As consultas rodam localmente, sobre os bancos SQLite do BIRD.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from config.settings import BRONZE

DIR_BANCOS = BRONZE / "extraido" / "dev_databases"


@dataclass
class ResultadoExecucao:
    """Resultado de uma tentativa de execução.

    `linhas` é a lista de tuplas retornadas, já normalizada (ver
    `normalizar_resultado`). É o insumo da métrica de acurácia, não do agente.
    """

    sucesso: bool
    linhas: Optional[List[Tuple]] = None
    erro: Optional[str] = None

    @property
    def assinatura(self) -> Optional[str]:
        """Hash estável do resultado, para comparação entre execuções.

        As linhas são ordenadas antes do hash: a ordem em que o banco devolve as
        linhas não deve afetar o veredito de acerto.
        """
        if not self.sucesso:
            return None
        return hashlib.sha256(
            json.dumps(self.linhas, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()


def normalizar_resultado(linhas: Sequence[Sequence]) -> List[Tuple]:
    """Normaliza o resultado para comparação.

    Ordena as linhas e converte cada célula para um tipo estável. Sem isso, duas
    consultas equivalentes podem divergir por ordem de linha ou por diferença de
    representação numérica (ex.: 1 vs 1.0).
    """
    convertidas = []
    for linha in linhas:
        convertidas.append(
            tuple(_normalizar_celula(c) for c in linha)
        )
    return sorted(convertidas, key=lambda r: json.dumps(r, default=str))


def _normalizar_celula(valor):
    """Reduz a célula a uma forma comparável entre representações."""
    if valor is None:
        return None
    if isinstance(valor, float) and valor.is_integer():
        return int(valor)
    if isinstance(valor, bytes):
        return valor.decode("utf-8", errors="replace")
    if isinstance(valor, (int, float, str)):
        return valor
    return str(valor)


class ExecutorSQL:
    """Executa SQL sobre o banco SQLite de um domínio.

    Mantém uma conexão por domínio, aberta sob demanda. As consultas rodam em
    modo somente leitura — o agente não deve escrever no banco do experimento.
    """

    def __init__(self, dominio: str, timeout_s: float = 30.0) -> None:
        self.dominio = dominio
        self.timeout_s = timeout_s
        self._caminho = DIR_BANCOS / dominio / f"{dominio}.sqlite"
        self._conexao: Optional[sqlite3.Connection] = None

        if not self._caminho.exists():
            raise FileNotFoundError(
                f"Banco nao encontrado: {self._caminho}\n"
                "Rode scripts/01_ingestao_bronze.py primeiro."
            )

    def _obter_conexao(self) -> sqlite3.Connection:
        if self._conexao is None:
            uri = f"file:{self._caminho}?mode=ro"
            self._conexao = sqlite3.connect(uri, uri=True, timeout=self.timeout_s)
            self._conexao.text_factory = lambda b: b.decode("utf-8", errors="replace")
        return self._conexao

    def executar(self, sql: str, limitar_linhas: int = 10000) -> ResultadoExecucao:
        """Executa uma consulta e devolve o resultado normalizado.

        O limite de linhas existe para conter consultas acidentais sobre tabelas
        grandes; ele é alto o bastante para não truncar nenhuma resposta correta
        do recorte.
        """
        conexao = self._obter_conexao()

        # Uma conexão em modo somente-leitura ainda recusa DDL/DML, mas o
        # sqlite3 abre transação implícita. O rollback garante que uma falha no
        # meio de um lote não deixe a conexão presa.
        try:
            cursor = conexao.execute(sql)
            linhas = cursor.fetchmany(limitar_linhas)
        except Exception as exc:  # noqa: BLE001 — a mensagem é o insumo do agente
            try:
                conexao.rollback()
            except sqlite3.Error:
                pass
            return ResultadoExecucao(sucesso=False, erro=_mensagem_erro(exc))
        else:
            return ResultadoExecucao(sucesso=True, linhas=normalizar_resultado(linhas))

    def fechar(self) -> None:
        if self._conexao is not None:
            self._conexao.close()
            self._conexao = None

    def __enter__(self) -> "ExecutorSQL":
        return self

    def __exit__(self, *_exc) -> None:
        self.fechar()


def _mensagem_erro(exc: Exception) -> str:
    """Converte a exceção do motor em mensagem curta para o agente.

    A mensagem do SQLite já é informativa ("no such column: X"). O prefixo é
    omitido para não gastar tokens com texto que o modelo não usa.
    """
    texto = str(exc).strip() or exc.__class__.__name__
    return texto[:500]


def comparar_resultados(a: ResultadoExecucao, b: ResultadoExecucao) -> bool:
    """Compara dois resultados executados, independentemente da formulação do SQL.

    É a definição operacional da Execution Accuracy: o que importa é o conjunto
    de linhas devolvido, não o texto da consulta. Consultas formuladas de forma
    distinta que produzem o mesmo resultado contam como acerto.
    """
    if not a.sucesso or not b.sucesso:
        return False
    return a.assinatura == b.assinatura
