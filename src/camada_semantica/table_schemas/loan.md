# loan

**Tipo:** Fato · **Grão:** uma linha por empréstimo · **Chave:** `loan_id`

## Propósito

Empréstimos concedidos, com situação, valor, prazo e parcelas.

## Colunas

| Coluna | Significado | Tipo | Observação |
|---|---|---|---|
| `loan_id` | identificador do empréstimo | inteiro | chave |
| `account_id` | conta que recebeu o empréstimo | inteiro | liga a `account` |
| `date` | data de concessão | data | `YYYY-MM-DD` |
| `amount` | valor concedido | inteiro | |
| `duration` | prazo em meses | inteiro | |
| `payments` | valor da parcela mensal | real | |
| `status` | **situação do contrato** | texto | ver valores abaixo |

## Valores de `status`

**Char único maiúsculo.** É a coluna que define inadimplência.

| Valor exato | Significado | Ocorrências |
|---|---|---|
| `A` | contrato encerrado, **sem problema** | 203 |
| `B` | contrato encerrado, **com problema** | 31 |
| `C` | contrato **em andamento** | 403 |
| `D` | contrato **em inadimplência** | 45 |

> ⚠️ **`C` não é inadimplência.** É contrato ativo e em dia. Tratar `C` como
> problema inverte o resultado de qualquer taxa de inadimplência — e como `C` é o
> valor mais frequente (403), o erro domina o número.

> ⚠️ **`A` não é "aprovado" nem "ativo"** — é contrato já encerrado sem
> problemas. A leitura intuitiva da letra engana.

> ⚠️ Comparar com minúscula (`status = 'a'`) retorna vazio sem erro.

## Como calcular inadimplência

A taxa de inadimplência é a proporção de contratos **encerrados** que
terminaram com problema:

```
inadimplentes = status IN ('B','D')
base          = status IN ('A','B','C','D')
taxa          = inadimplentes / base
```

Incluir `C` na base é uma escolha: contratos em andamento ainda não têm desfecho.
A pergunta precisa dizer se eles entram.

## Como usar

- "Empréstimos em andamento" → `status = 'C'`
- "Empréstimos inadimplentes" → `status = 'D'`
- "Empréstimos com problema" → `status IN ('B','D')`
- "Quantos empréstimos a conta X tem" → contar linhas de `loan` por `account_id`
- "Quantas contas têm empréstimo" → `COUNT(DISTINCT account_id)`, porque o join
  `account → loan` é 1:N

## Notas de qualidade

- Sem nulos em `status`
- `amount` está na moeda local, sem unidade explícita na coluna
- 682 empréstimos no total
