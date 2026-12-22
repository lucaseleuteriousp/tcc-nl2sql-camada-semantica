# disp

**Tipo:** Ponte · **Grão:** uma linha por vínculo cliente–conta · **Chave:** `disp_id`

## Propósito

Liga clientes a contas e define **qual é o papel do cliente naquela conta**. É a
tabela mais importante para navegar do cliente até qualquer dado financeiro.

## Colunas

| Coluna | Significado | Tipo | Observação |
|---|---|---|---|
| `disp_id` | identificador do vínculo | inteiro | chave |
| `client_id` | cliente | inteiro | liga a `client` |
| `account_id` | conta | inteiro | liga a `account` |
| `type` | **papel do cliente na conta** | texto | ver valores abaixo |

## Valores de `type`

| Valor exato | Significado | Ocorrências |
|---|---|---|
| `OWNER` | titular da conta | 4.500 |
| `DISPONENT` | **disponente** — autorizado a movimentar | 869 |

> ⚠️ `DISPONENT` **não é** sinônimo de titular. É quem tem permissão de
> movimentar a conta sem ser o dono. Perguntas que usam a palavra "disponente"
> (ou "disponent") pedem `type = 'DISPONENT'`, e perguntas que pedem "clientes"
> ou "titulares" pedem `type = 'OWNER'`.

> ⚠️ A grafia é `DISPONENT`, sem o "E" final de "disponente". Escrever
> `'DISPONENTE'` retorna vazio sem erro.

## Papel no modelo

```
client ──1:N──> disp ──N:1──> account
```

> ⚠️ **Não existe chave estrangeira direta entre `client` e `account`.** O
> caminho é sempre por `disp`. Uma consulta que tente `client JOIN account` por
> `client_id` ou `account_id` diretamente **falha** — as colunas não existem na
> tabela errada.

> ⚠️ `card` também não se liga direto a `account`: passa por `disp`.

## Como usar

- "Contas do cliente X" → `disp` filtrando `client_id`, sem filtrar `type` se a
  pergunta não distinguir papel
- "Titulares" → `type = 'OWNER'`
- "Disponentes" → `type = 'DISPONENT'`
- Como um cliente pode ter mais de um vínculo, contar clientes após join com
  `disp` exige `COUNT(DISTINCT client_id)`

## Notas de qualidade

- Sem nulos em nenhuma coluna
- 5.369 vínculos para 5.369 clientes — mas o grão é o vínculo, não o cliente
