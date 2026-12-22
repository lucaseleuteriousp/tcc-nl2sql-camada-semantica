"""Registro de execução.

Cada execução do agente gera um registro em JSONL, que é o insumo de todas as métricas do trabalho:
acurácia, alucinação e custo são calculadas a partir destes registros, não do
estado em memória do agente.

O registro é append-only e gravado a cada execução, não ao final do lote. Uma
coleta interrompida no meio preserva o que já foi executado — repetir a bateria
inteira por causa de uma falha tardia desperdiçaria tokens pagos.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from config.settings import RESULTADOS


@dataclass
class RegistroExecucao:
    """Uma execução do agente sobre uma pergunta, em um cenário.

    Campos de contexto experimental (cenário, modelo, prompt, hash da
    documentação) são gravados por execução, e não apenas no cabeçalho do
    arquivo: se um parâmetro mudar no meio da coleta, o registro permite
    identificar exatamente onde ocorreu a quebra.
    """

    # --- Identificação ---
    run_id: str
    question_id: int
    db_id: str
    dificuldade: Optional[str]

    # --- Tratamento experimental ---
    cenario: str
    contexto_hash: str
    camada_versao: Optional[str] = None

    # --- Modelo e parâmetros ---
    modelo: str = ""
    temperatura: float = 0.0
    max_tokens: int = 0
    prompt_versao: str = ""
    prompt_hash: str = ""

    # --- Resultado do agente ---
    sql_gerado: Optional[str] = None
    status_execucao: str = "nao_executado"  # ok | erro | sem_sql
    erro: Optional[str] = None
    iteracoes: int = 0
    repeticao: int = 1

    # --- Gabarito e avaliação ---
    sql_gabarito: Optional[str] = None
    resultado_hash: Optional[str] = None
    resultado_gabarito_hash: Optional[str] = None
    acerto: Optional[bool] = None
    categoria_erro: Optional[str] = None

    # --- Custo ---
    tokens_in: int = 0
    tokens_out: int = 0
    custo_usd: float = 0.0
    latencia_ms: int = 0

    # --- Rastreabilidade ---
    timestamp: str = ""
    erro_provedor: Optional[str] = None

    def para_dicionario(self) -> Dict[str, Any]:
        return asdict(self)


class GravadorResultados:
    """Escreve registros em JSONL, um por execução."""

    def __init__(self, caminho: Optional[Path] = None) -> None:
        if caminho is None:
            carimbo = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            caminho = RESULTADOS / f"execucao_{carimbo}.jsonl"
        self.caminho = Path(caminho)
        self.caminho.parent.mkdir(parents=True, exist_ok=True)

    def gravar(self, registro: RegistroExecucao) -> None:
        """Acrescenta uma linha ao arquivo.

        O flush a cada gravação é deliberado: sem ele, uma interrupção do
        processo perderia registros já contabilizados em custo.
        """
        linha = json.dumps(registro.para_dicionario(), ensure_ascii=False)
        with open(self.caminho, "a", encoding="utf-8") as f:
            f.write(linha + "\n")
            f.flush()

    def ler(self) -> List[Dict[str, Any]]:
        """Lê todos os registros do arquivo."""
        if not self.caminho.exists():
            return []
        with open(self.caminho, encoding="utf-8") as f:
            return [json.loads(linha) for linha in f if linha.strip()]


def novo_run_id() -> str:
    """Identificador curto e único de uma execução."""
    return uuid.uuid4().hex[:12]
