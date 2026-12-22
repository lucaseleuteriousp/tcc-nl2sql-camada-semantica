# card

**Tipo:** Dimensão · **Grão:** uma linha por cartão emitido · **Chave:** `card_id`

## Propósito

Cartões de crédito emitidos, com a categoria do cartão e a data de emissão.

## Colunas

| Coluna | Significado | Tipo | Observação |
|---|---|---|---|
| `card_id` | identificador do cartão | inteiro | chave |
| `disp_id` | **vínculo cliente–conta** | inteiro | liga a `disp`, não a `account` |
| `type` | **categoria do cartão** | texto | ver valores abaixo |
| `issued` | data de emissão | data | `YYYY-MM-DD` |

## Valores de `type`

| Valor exato | Significado | Ocorrências |
|---|---|---|
| `classic` | cartão padrão | 659 |
| `gold` | cartão premium | 88 |
| `junior` | cartão para menor de idade | 145 |

> ⚠️ Os valores estão em **minúsculas**. `'Gold'` ou `'GOLD'` retornam vazio sem
> erro — o mais provável de acontecer, porque `'gold'` aparece em perguntas
> escritas em linguagem natural com maiúscula.

## Papel no modelo

```
disp ──1:N──> card
```

> ⚠️ **`card` não se liga diretamente a `account`.** O caminho é
> `card → disp → account`. Consultas que tentem `card JOIN account` por
> `account_id` falham — a coluna não existe em `card`.

> ⚠️ Para chegar ao **cliente** dono do cartão: `card → disp → client`. O
> `disp.type` indica se aquele cliente é titular ou disponente.

## Como usar

- "Cartões gold" → `type = 'gold'`
- "Cartões emitidos em 1997" → filtrar `issued` pelo ano
- "Clientes com cartão" → join `card → disp → client`, com
  `COUNT(DISTINCT client_id)`
- "Cartões por categoria" → agrupar por `type`

## Notas de qualidade

- Sem nulos nas colunas usadas
- 892 cartões emitidos
- Nem toda conta tem cartão, e nem todo cliente tem cartão
