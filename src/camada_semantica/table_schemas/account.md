# account

**Tipo:** Fato · **Grão:** uma linha por conta bancária · **Chave:** `account_id`

## Propósito

Cadastro das contas bancárias. É o **centro do modelo**: quase todo caminho de
análise passa por aqui, porque transações, empréstimos e ordens se ligam à conta,
e a conta se liga ao distrito da agência.

## Colunas

| Coluna | Significado | Tipo | Observação |
|---|---|---|---|
| `account_id` | identificador da conta | inteiro | chave |
| `district_id` | **distrito da agência** | inteiro | liga a `district`; ver armadilha |
| `frequency` | **periodicidade do extrato** | texto | ver valores abaixo |
| `date` | data de abertura da conta | data | formato `YYYY-MM-DD` |

## Valores de `frequency`

Define **quando o extrato é emitido** — e é por isso que a coluna responde a
perguntas sobre "emissão após transação":

| Valor exato | Significado | Ocorrências |
|---|---|---|
| `POPLATEK MESICNE` | mensal | 4.167 |
| `POPLATEK TYDNE` | semanal | 240 |
| `POPLATEK PO OBRATU` | **após transação** | 93 |

> ⚠️ Os valores estão em **tcheco**. Comparar com texto em inglês (`'monthly'`,
> `'after transaction'`) retorna vazio **sem erro** — a consulta executa e devolve
> zero linhas, o que é indistinguível de "não há nenhuma".

> ⚠️ A forma correta de dizer "emissão após transação" é
> `frequency = 'POPLATEK PO OBRATU'`. É o valor mais raro dos três (93 contas),
> o que agrava o erro: quem erra o texto não percebe que deveria haver resultado.

## Armadilha: duas fontes de região

`account.district_id` é o distrito da **agência** onde a conta foi aberta.
`client.district_id` é o distrito onde o **cliente mora**. São campos
diferentes, em tabelas diferentes, e **podem divergir para a mesma conta**.

A pergunta define qual usar:

| A pergunta diz | Use |
|---|---|
| "onde a conta foi aberta", "agência", "filial" | `account.district_id` |
| "onde o cliente mora", "clientes que vivem em" | `client.district_id` |

## Como usar

- Contar contas: `COUNT(*)` sobre `account`, sem join, é seguro
- Contar contas **com alguma condição em outra tabela** (ex.: que têm empréstimo):
  use `COUNT(DISTINCT account_id)`, porque o join com `loan` ou `trans` é 1:N e
  **infla** a contagem
- `date` é a data de abertura — perguntas sobre "contas abertas em 1994" usam
  esta coluna, não a data da transação

## Notas de qualidade

- `frequency` não tem nulos
- `date` cobre 1993–1998
- A tabela tem 4.500 contas
