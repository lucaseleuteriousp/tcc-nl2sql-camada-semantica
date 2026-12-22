# district

**Tipo:** Dimensão · **Grão:** uma linha por distrito · **Chave:** `district_id`

## Propósito

Cadastro dos 77 distritos da República Tcheca onde a instituição opera. É a
tabela que dá **contexto geográfico e socioeconômico** a tudo: sem ela, não há
como responder perguntas sobre região, salário, desemprego ou criminalidade.

## Colunas

O nome das colunas é um código (`A2`–`A16`) e **não indica o conteúdo**. O
significado só existe na documentação — é a motivação central deste trabalho.

| Coluna | Significado | Tipo | Observação |
|---|---|---|---|
| `district_id` | identificador do distrito | inteiro | chave |
| `A2` | **nome do distrito** | texto | ex.: `Benesov`, `Brno - mesto` |
| `A3` | **região** | texto | ver valores abaixo |
| `A4` | número de habitantes | inteiro | |
| `A5` | municípios com menos de 499 hab. | inteiro | |
| `A6` | municípios com 500–1999 hab. | inteiro | |
| `A7` | municípios com 2000–9999 hab. | inteiro | |
| `A8` | municípios com mais de 10000 hab. | inteiro | |
| `A9` | — | — | **NÃO USAR.** Sem significado documentado |
| `A10` | proporção de habitantes urbanos | real | |
| `A11` | **salário médio** | inteiro | |
| `A12` | taxa de desemprego em 1995 | real | |
| `A13` | taxa de desemprego em 1996 | real | |
| `A14` | empreendedores por 1000 hab. | inteiro | |
| `A15` | **crimes cometidos em 1995** | inteiro | |
| `A16` | **crimes cometidos em 1996** | inteiro | |

A hierarquia territorial é `município < distrito < região`: as colunas `A5`–`A8`
contam municípios dentro de um distrito, e `A3` agrupa distritos em regiões.

## Valores de `A3` (região)

Oito valores, e a **capitalização é irregular** — é uma armadilha real:

| Valor exato | Observação |
|---|---|
| `Prague` | **capitalizado** |
| `central Bohemia` | minúsculo |
| `east Bohemia` | minúsculo |
| `north Bohemia` | minúsculo |
| `north Moravia` | minúsculo |
| `south Bohemia` | minúsculo |
| `south Moravia` | minúsculo |
| `west Bohemia` | minúsculo |

> ⚠️ **`Prague` começa com maiúscula e todos os demais começam com minúscula.**
> A comparação de texto é sensível a caixa: escrever `'North Bohemia'` (como a
> pergunta costuma formular, capitalizado) **não retorna nenhuma linha, sem erro**.
> A forma armazenada é `'north Bohemia'`.

> ⚠️ A pergunta pode citar uma **cidade** (ex.: `Tabor`) ou um **distrito**
> (ex.: `Benesov`). Cidade e distrito não estão em `A3` — a cidade aparece em
> `client`/`account` via outros campos, e o distrito está em `A2`. Só a região
> está em `A3`.

## Como usar

- Perguntas sobre **região** → `A3`
- Perguntas sobre **salário médio** → `A11`
- Perguntas sobre **desemprego** → `A12` (1995) ou `A13` (1996); a pergunta
  precisa dizer o ano
- Perguntas sobre **criminalidade** → `A15` (1995) ou `A16` (1996)
- `A9` **nunca** deve ser usada

## Notas de qualidade

- Todas as 77 linhas estão preenchidas nas colunas documentadas
- Os valores são **estáticos no tempo**: a tabela reflete um recorte único, e
  `A12`/`A13`, `A15`/`A16` são as únicas séries temporais (dois anos cada)
- Não há valores nulos nas colunas usadas em análise
