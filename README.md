# Camada semântica na geração de SQL por agentes baseados em LLM

Código, camada semântica, bateria de perguntas e resultados do experimento da monografia:

> PEREIRA, Lucas Eleutério. **Avaliação do impacto de uma camada de metadados semânticos avançada na geração de consultas SQL por agentes baseados em LLM: um estudo comparativo sobre acurácia, alucinação e custo computacional.** Monografia (Especialização em Engenharia de Dados e Big Data) – PECE, Escola Politécnica da USP, São Paulo, 2026.

## O experimento

O mesmo agente, com o mesmo modelo e o mesmo prompt, responde a 195 perguntas dos domínios `financial` e `california_schools` do BIRD em dois cenários:

| Cenário | No código | O que o agente recebe |
|---|---|---|
| 1 | `T0` | Documentação básica: esquema e descrições do BIRD |
| 2 | `T1` | O mesmo do Cenário 1, mais a camada semântica |

Cada pergunta é repetida três vezes por cenário, o que dá 1.170 execuções por rodada.

## Resultados

| | Cenário 1 | Cenário 2 |
|---|---|---|
| Acurácia de execução | 54,4% | 59,1% |
| Desalinhamento de predicado | 134 | 98 |
| Erro de caminho de junção | 100 | 117 |
| Custo por consulta | US$ 0,0023 | US$ 0,0104 |

A diferença de acurácia é de 4,8 pontos percentuais (IC 95%: 2,1 a 7,5; p = 0,001 no teste de permutação pareado).

Houve duas rodadas. A primeira (12/10/2026) usou uma versão inicial da camada, sem a enumeração dos valores das colunas, e não teve efeito. Os resultados acima são da segunda (13/10/2026). A camada publicada aqui é a da segunda rodada.

## Estrutura

```
config/settings.py        parâmetros fixados: modelo, temperatura, limites
data/                     bancos do BIRD (não versionados, ver data/README.md)
src/camada_semantica/     a camada semântica do Cenário 2
src/agente/               contexto, ciclo do agente, prompts, chamada ao modelo, registro
src/avaliacao/            classificação dos erros e métricas
scripts/                  etapas do experimento
experiments/perguntas/    bateria de perguntas
experiments/resultados/   registros das duas rodadas, em JSONL
```

## Como reproduzir a análise

Não precisa de chave de API: usa os registros já gravados.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

R=experiments/resultados/execucao_20261013T154646Z

python scripts/07_classificar.py $R.jsonl                        # tipos de erro
python scripts/03_relatorio.py ${R}_classificado.jsonl           # acurácia, alucinação e custo
python scripts/11_analise_estatistica.py ${R}_classificado.jsonl # teste de permutação
```

## Como rodar o experimento

Precisa dos bancos do BIRD (`data/README.md`) e de uma chave da API do Gemini.

```bash
cp .env.example .env                      # preencha GEMINI_API_KEY
python scripts/01_ingestao_bronze.py      # extrai os dois domínios
python scripts/10_gerar_bateria.py        # gera as 195 perguntas
python scripts/09_auditoria_gabarito.py   # triagem automática do gabarito

python scripts/04_executar.py --repeticoes 3 --dry-run   # só estima as chamadas
python scripts/04_executar.py --repeticoes 3             # executa
```

A segunda rodada custou US$ 7,45. As respostas do modelo podem variar entre execuções, mesmo com temperatura zero.

## Dados

As perguntas, as consultas de referência e os bancos são do [BIRD](https://bird-bench.github.io/) (Li et al., 2023) e seguem os termos do benchmark.
