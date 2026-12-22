# client

**Tipo:** Dimensão · **Grão:** uma linha por cliente · **Chave:** `client_id`

## Propósito

Dados demográficos dos clientes. É a origem das perguntas sobre **gênero, idade
e local de moradia**.

## Colunas

| Coluna | Significado | Tipo | Observação |
|---|---|---|---|
| `client_id` | identificador do cliente | inteiro | chave |
| `birth_date` | data de nascimento | texto | formato `YYMMDD` como texto, não data |
| `gender` | sexo | texto | `'F'` (feminino) ou `'M'` (masculino) |
| `district_id` | **distrito de moradia** | inteiro | liga a `district`; ver armadilha em `account` |

## Valores de `gender`

Apenas dois: `'F'` (2.645 clientes) e `'M'` (2.724). **Maiúsculos e de um
caractere** — `'female'` ou `'f'` não retornam linha.

## Armadilha: `birth_date` é texto, não data

A coluna guarda seis dígitos (`YYMMDD`) como **texto**. Consequências:

- Comparar com data (`birth_date > '1990-01-01'`) **não funciona** como esperado
- Para ordenar por idade, `ORDER BY birth_date` funciona porque o formato
  `YYMMDD` é lexicograficamente ordenável — mas só dentro do mesmo século
- Para calcular idade, é preciso converter

> ⚠️ **"O cliente mais velho"** é o de **menor** `birth_date` (nascimento mais
> antigo). Perguntas sobre "mais velho" e "mais novo" invertem a direção da
> ordenação, e é um erro frequente.

## Como usar

- "Clientes do sexo feminino" → `gender = 'F'`
- "Clientes que moram na região X" → join com `district` por
  `client.district_id`, filtrando `A3`
- Cliente **não se liga direto a conta**: é obrigatório passar por `disp`

## Notas de qualidade

- Sem nulos em `gender` nem em `district_id`
- A tabela tem 5.369 clientes
- `client_id` não é sequencial na ordem de cadastro — não inferir antiguidade
  pelo identificador
