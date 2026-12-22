"""Configuração central do experimento.

Fonte única de verdade para caminhos, domínios e parâmetros do experimento.
Lido pelos scripts e pelo agente.
"""

from pathlib import Path
import os

RAIZ = Path(__file__).resolve().parent.parent

# Carrega o .env antes de qualquer leitura de ambiente. Sem esta chamada o
# arquivo existe mas nunca é lido, e as credenciais e parâmetros definidos nele
# são silenciosamente ignorados — o agente falharia por chave ausente mesmo com
# o .env preenchido.
#
# `override=False` preserva variáveis já exportadas no shell, que têm precedência
# sobre o arquivo. É o que se espera ao rodar um teste pontual com um modelo
# diferente sem editar o .env.
try:
    from dotenv import load_dotenv

    load_dotenv(RAIZ / ".env", override=False)
except ImportError:  # dotenv é opcional; variáveis exportadas no shell bastam
    pass

# --- Caminhos ---
DATA = RAIZ / "data"
BRONZE = DATA / "bronze"
EXPERIMENTS = RAIZ / "experiments"
PERGUNTAS = EXPERIMENTS / "perguntas"
RESULTADOS = EXPERIMENTS / "resultados"
CAMADA_SEMANTICA = RAIZ / "src" / "camada_semantica"

# --- Recorte do BIRD ---
# Domínios escolhidos por serem os dois analisados em bird_noise_2024,
# o que permite justificar a escolha com dado de ruído publicado.
DOMINIOS = ["financial", "california_schools"]

# --- Parâmetros do experimento ---
CENARIOS = ["T0", "T1"]  # T0 = documentação básica, T1 = camada semântica

# --- LLM (lido do ambiente; nunca hardcoded) ---
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-3.8-flash")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.0"))
LLM_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "2048"))

# Orçamento de tokens de raciocínio (modelos Gemini). Zero desativa o raciocínio
# estendido. O padrão é zero por dois motivos medidos no mesmo prompt: com
# raciocínio, a chamada levou 146s e reportou 191 tokens de saída (174 deles de
# raciocínio); sem, levou 3,8s e 12 tokens. A diferença de latência inviabiliza
# a coleta, e os tokens de raciocínio inflariam a dimensão de custo com um
# artefato do padrão do provedor, não do tratamento experimental.
#
# O valor é registrado junto aos resultados. Definir como vazio remove o
# parâmetro da requisição, para provedores que não o aceitam.
_valor_thinking = os.getenv("LLM_THINKING_BUDGET", "0").strip()
LLM_THINKING_BUDGET = int(_valor_thinking) if _valor_thinking else None

# --- Limites do agente ---
MAX_ITERACOES = 3  # mesmo limite do supervisor-coder em hep_agents_2025
