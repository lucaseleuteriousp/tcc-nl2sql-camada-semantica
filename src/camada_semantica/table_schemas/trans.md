# trans

**Tipo:** Fato · **Grão:** uma linha por transação · **Chave:** `trans_id`

## Propósito

Movimentações financeiras. É a **tabela mais volumosa** do domínio (mais de 1
milhão de linhas) e a origem das perguntas sobre movimentação, saldo e tipo de
operação.

## Colunas

| Coluna | Significado | Tipo | Observação |
|---|---|---|---|
| `trans_id` | identificador da transação | inteiro | chave |
| `account_id` | conta movimentada | inteiro | liga a `account` |
| `date` | data da transação | data | `YYYY-MM-DD` |
| `type` | **sentido do movimento** | texto | ver valores abaixo |
| `operation` | **modo da operação** | texto | ver valores abaixo |
| `amount` | valor movimentado | inteiro | |
| `balance` | **saldo após a transação** | inteiro | ver armadilha |
| `k_symbol` | **categoria da operação** | texto | ver valores abaixo |
| `bank` | banco da contraparte | texto | preenchido só em transferência |
| `account` | conta da contraparte | texto | preenchido só em transferência |

## Valores de `type` (sentido)

| Valor exato | Significado | Ocorrências |
|---|---|---|
| `PRIJEM` | **crédito** — entrada de dinheiro | 405.083 |
| `VYDAJ` | **débito** — saída de dinheiro | 634.571 |
| `VYBER` | **saque** — retirada em dinheiro | 16.666 |

> ⚠️ São **três** valores, não dois. `VYBER` (saque) é distinto de `VYDAJ`
> (débito): ambos tiram dinheiro, mas por mecanismos diferentes. Somar os dois
> como "saída" distorce a análise; ignorar `VYBER` também.

> ⚠️ "Quantia total movimentada" é ambíguo: pode ser entrada, saída, ou a soma
> dos dois. A pergunta define.

## Valores de `operation` (modo)

| Valor exato | Significado |
|---|---|
| `VYBER KARTOU` | saque com cartão |
| `VKLAD` | depósito |
| `PREVOD Z UCTU` | transferência **recebida** de outra conta |
| `PREVOD NA UCET` | transferência **enviada** para outra conta |
| `VYBER` | saque em dinheiro |

Há também valores nulos (183.114 linhas), que não devem ser filtrados por
igualdade sem antes decidir o que representam.

## Valores de `k_symbol` (categoria)

| Valor exato | Significado |
|---|---|
| `POJISTNE` | seguro |
| `SIPO` | pagamento de serviços domésticos |
| `LEASING` | leasing |
| `UVER` | empréstimo |
| `DUCHOD` | aposentadoria |
| `UROK` | juros creditados |
| `SANKC. UROK` | juros de mora |
| `SLUZBY` | serviços |

A maior parte das linhas (481.881) tem `k_symbol` nulo — são transações sem
categoria atribuída. **Filtrar por `k_symbol` reduz drasticamente o conjunto**, e
a pergunta precisa justificar esse recorte.

## Armadilha central: `balance` não é aditivo

`balance` é o **saldo da conta após aquela transação**, um valor de estado — não
um valor de movimento.

> ⚠️ **Somar `balance` não tem significado.** A soma dos saldos de todas as
> transações de uma conta não é o saldo da conta nem o total movimentado. Para
> "total movimentado", use `amount`. Para "saldo", use `balance` de uma transação
> específica, ou `AVG(balance)` se a pergunta pedir saldo médio.

É o erro de agregação mais comum neste domínio, e o mais difícil de perceber: a
consulta executa e devolve um número plausível.

## Como usar

- "Movimentação total" → `SUM(amount)`, definindo `type` conforme a pergunta
- "Saldo médio" → `AVG(balance)`
- "Transações de crédito" → `type = 'PRIJEM'`
- "Saque com cartão" → `operation = 'VYBER KARTOU'`
- "Transações de 1997" → filtrar `date` pelo ano

## Notas de qualidade

- `balance` e `amount` têm unidades diferentes das de `loan.amount` — não somar
  entre tabelas
- `bank` e `account` só fazem sentido em transferências; são nulos no resto
- Cobre 1993–1998
