# Camada semântica

Metadados semânticos em **markdown estruturado**, que o agente lê como contexto
obrigatório antes de gerar SQL.

| Arquivo | Papel |
|---|---|
| `GENERAL_TABLE_SCHEMAS.md` | **Ponto de entrada:** índice das tabelas e onde estão os erros |
| `TABLES_RELATIONS.md` | Diagramas, caminhos de join, armadilhas relacionais |
| `BUSINESS_RULES.md` | **Núcleo:** processos, métricas, restrições e enumerações |
| `table_schemas/<tabela>.md` | **Detalhamento por tabela:** colunas, valores exatos, armadilhas |
| `query_examples/<dominio>.md` | SQLs prontos, validados contra o banco real |

O conteúdo é o **tratamento experimental** (cenário T1) — alterá-lo altera o
experimento. A versão da camada é registrada em cada execução (`camada_versao`).

## Por que o detalhamento por tabela existe

A primeira versão da camada tinha só o índice de tabelas e as métricas. O
resultado do experimento mostrou onde ela falhava: o ganho aparecia **apenas**
nas métricas que entregam informação não-inferível — o valor exato de uma string,
a fórmula exata de uma taxa — e era nulo no resto.

O motivo é que saber *qual tabela* consultar não basta quando o difícil é saber
*qual valor* usar. `district.A3` guarda `'north Bohemia'` em minúscula; a pergunta
diz "North Bohemia". Nenhuma documentação de estrutura resolve isso — só a
enumeração dos valores.

Os schemas por tabela existem para fechar essa lacuna: cada um traz a definição
de cada coluna **e a lista dos valores exatos que ela guarda**.

**Validação:** todos os SQLs de `query_examples/` foram executados contra os
bancos do BIRD e retornam resultado. Nenhum exemplo é hipotético.

**Last Updated**: 2026-10-13 | **Schema Version**: 2.0
