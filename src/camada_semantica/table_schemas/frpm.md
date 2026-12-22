# frpm

**Tipo:** Fato · **Grão:** uma linha por escola · **Chave:** `CDSCode`

## Propósito

Contagens de refeição gratuita e de preço reduzido, e a matrícula correspondente.
É a **base do indicador socioeconômico** do domínio: quase toda pergunta sobre
"elegibilidade" ou "alunos carentes" passa por aqui.

## Colunas

O grão é a escola, e a chave é a mesma de `schools` — mas o **nome da escola
muda**: aqui é `School Name`, em `schools` é `School`.

| Coluna | Significado |
|---|---|
| `CDSCode` | código da escola (chave) |
| `School Name` | nome da escola |
| `District Name` | nome do distrito |
| `County Name` | nome do condado |
| `Academic Year` | ano letivo |
| `Charter School (Y/N)` | **escola charter** — ver armadilha |
| `Charter Funding Type` | modelo de financiamento da charter |
| `Low Grade`, `High Grade` | faixa de séries atendida |
| `NSLP Provision Status` | situação no programa de alimentação |
| `Enrollment (K-12)` | matrícula da educação básica |
| `Enrollment (Ages 5-17)` | matrícula de 5 a 17 anos |
| `Free Meal Count (K-12)` | alunos elegíveis a refeição gratuita (K-12) |
| `Free Meal Count (Ages 5-17)` | idem, na faixa 5–17 |
| `FRPM Count (K-12)` | elegíveis a gratuita **ou preço reduzido** (K-12) |
| `FRPM Count (Ages 5-17)` | idem, 5–17 |
| `Percent (%) Eligible Free (K-12)` | **percentual pronto** — ver armadilha |
| `Percent (%) Eligible FRPM (K-12)` | idem, FRPM |
| `Percent (%) Eligible Free (Ages 5-17)` | idem, 5–17 |
| `Percent (%) Eligible FRPM (Ages 5-17)` | idem, FRPM 5–17 |
| `IRC` | sem significado documentado — **não usar** |

## Armadilha: existem duas variantes que não podem ser misturadas

| Métrica | Numerador | Denominador |
|---|---|---|
| **Refeição gratuita** (K-12) | `Free Meal Count (K-12)` | `Enrollment (K-12)` |
| **Refeição gratuita** (5–17) | `Free Meal Count (Ages 5-17)` | `Enrollment (Ages 5-17)` |
| **FRPM** (K-12) | `FRPM Count (K-12)` | `Enrollment (K-12)` |
| **FRPM** (5–17) | `FRPM Count (Ages 5-17)` | `Enrollment (Ages 5-17)` |

> ⚠️ **"Refeição gratuita" e "FRPM" são métricas diferentes.** FRPM (free or
> reduced-price meal) inclui a faixa de preço reduzido e é sempre maior. Trocar
> uma pela outra produz um número plausível e errado.

> ⚠️ **A faixa etária muda o resultado.** K-12 e Ages 5-17 são conjuntos de
> alunos distintos, com contagens e matrículas próprias. A pergunta define qual.

## Armadilha: a coluna de percentual pronto

A tabela tem `Percent (%) Eligible Free (K-12)` — o percentual já calculado. Ainda
assim, **a taxa costuma ser pedida como razão entre as contagens**, e as duas
formas podem divergir:

- A coluna pronta é arredondada e usa a base de matrícula do próprio registro
- A razão calculada usa exatamente as contagens que a pergunta nomeia

> ⚠️ Quando a pergunta descreve a **fórmula** ("a razão entre X e Y"), calcule.
> Quando ela pede "o percentual de", a coluna pronta pode ser aceitável — mas a
> divergência é uma fonte de erro silencioso.

## Armadilha: `Charter School (Y/N)` usa 0 e 1

| Valor | Significado |
|---|---|
| `1` | é charter |
| `0` | não é charter |
| *(nulo)* | não informado |

> ⚠️ **O nome da coluna diz `(Y/N)` mas os valores são `1` e `0`.** Escrever
> `= 'Y'` retorna vazio sem erro. O mesmo vale para `schools.Charter`.

## Armadilha: nomes de coluna com espaço e parêntese

Colunas como `Enrollment (K-12)` e `Free Meal Count (Ages 5-17)` **exigem aspas
duplas** em SQL. Sem aspas, a consulta falha com erro de sintaxe — o que, ao
menos, é visível.

## Armadilha: divisão por zero

`Enrollment` pode ser zero em alguns registros. Dividir retorna nulo, e a linha
desaparece silenciosamente do resultado. Filtrar `Enrollment > 0` antes de
dividir é o procedimento correto.

## Notas de qualidade

- Cobre escolas com matrícula registrada; cerca de 9.986 registros
- `IRC` não tem significado documentado
- Nem toda escola de `schools` aparece aqui
