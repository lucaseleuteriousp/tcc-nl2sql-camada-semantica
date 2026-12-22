# order

**Tipo:** Fato · **Grão:** uma linha por ordem permanente · **Chave:** `order_id`

## Propósito

Ordens de pagamento **permanentes** — instruções recorrentes de débito, como
débito automático de serviços. Não confundir com transações avulsas.

## Colunas

| Coluna | Significado | Tipo | Observação |
|---|---|---|---|
| `order_id` | identificador da ordem | inteiro | chave |
| `account_id` | conta debitada | inteiro | liga a `account` |
| `bank_to` | banco de destino | texto | código de duas letras |
| `account_to` | conta de destino | inteiro | |
| `amount` | valor da ordem | real | |
| `k_symbol` | **categoria da ordem** | texto | ver valores abaixo |

## Valores de `k_symbol`

| Valor exato | Significado | Ocorrências |
|---|---|---|
| `SIPO` | pagamento de serviços domésticos | 3.502 |
| `LEASING` | leasing | 341 |
| `POJISTNE` | seguro | 532 |
| `UVER` | empréstimo | 717 |
| *(vazio)* | sem categoria | 1.379 |

> ⚠️ Há um valor **vazio** (string vazia), além dos quatro nomeados. Filtrar por
> uma categoria específica exclui tanto o vazio quanto as outras — o que é
> correto quando a pergunta nomeia a categoria, mas precisa ser consciente.

## Como usar

- "Ordens de seguro" → `k_symbol = 'POJISTNE'`
- "Ordens da conta X" → filtrar `account_id`
- A tabela é pequena e aparece em poucas perguntas; o caminho de join é
  `order → account`, e daí para `client` via `disp`

## Notas de qualidade

- 6.471 ordens
- `amount` está na moeda local, sem unidade na coluna
- O valor vazio em `k_symbol` não é nulo, é string vazia — comparações com `IS
  NULL` não o capturam
