# satscores

**Tipo:** Fato · **Grão:** uma linha por escola (ou distrito) com resultado · **Chave:** `cds`

## Propósito

Resultados do SAT por escola: número de participantes, médias por área e
contagem de alunos acima de 1500 pontos.

## Colunas

| Coluna | Significado | Observação |
|---|---|---|
| `cds` | **código da escola** | chave — **nome diferente** de `CDSCode` |
| `rtype` | **tipo de registro** | `'S'` (escola) ou `'D'` (distrito) |
| `sname` | **nome da escola** | em `schools` é `School`, em `frpm` é `School Name` |
| `dname` | nome do distrito | em `schools` é `District` |
| `cname` | nome do condado | em `schools` é `County` |
| `enroll12` | matrícula de 1ª a 12ª série | |
| `NumTstTakr` | número de participantes do SAT | |
| `AvgScrRead` | média em leitura | |
| `AvgScrMath` | média em matemática | |
| `AvgScrWrite` | média em redação | |
| `NumGE1500` | participantes com total acima de 1500 | |

## Armadilha: o nome da coluna de join é diferente

| Tabela | Coluna de ligação |
|---|---|
| `schools` | `CDSCode` |
| `frpm` | `CDSCode` |
| **`satscores`** | **`cds`** |

> ⚠️ São o **mesmo identificador com nomes diferentes**. Uma consulta que tente
> `schools.CDSCode = satscores.CDSCode` falha: a coluna não existe em
> `satscores`. E o inverso também.

> ⚠️ Os três nomes de escola também divergem: `School` (schools), `School Name`
> (frpm), `sname` (satscores). O mesmo vale para distrito e condado.

## Armadilha: cobertura desigual

`satscores` **não cobre todas as escolas** — só as que têm resultado de SAT
registrado.

> ⚠️ Um `INNER JOIN` com `satscores` **descarta silenciosamente** as escolas sem
> resultado, e o resultado encolhe sem aviso. Se a pergunta não exige dados de
> SAT, não inclua a tabela; se exige a existência do dado, o `INNER JOIN` é
> intencional; se exige a ausência (escolas sem SAT), use `LEFT JOIN` e filtre
> por nulo.

## Armadilha: `rtype` distingue escola de distrito

| Valor | Significado |
|---|---|
| `'S'` | registro de **escola** |
| `'D'` | registro de **distrito** (agregado) |

> ⚠️ Sem filtrar `rtype`, a mesma consulta mistura linhas de escola e de
> distrito, e as contagens saem infladas. Para análises por escola, filtrar
> `rtype = 'S'`.

## Como usar

- "Melhores escolas em matemática" → ordenar por `AvgScrMath`, filtrando nulos
- "Taxa de excelência em SAT" → razão entre `NumGE1500` e `NumTstTakr`
- "Escolas sem resultado de SAT" → `LEFT JOIN` a partir de `schools`, filtrando
  `cds IS NULL`

## Notas de qualidade

- `AvgScr*` têm nulos onde a escola não teve participante suficiente
- `NumTstTakr` pode ser zero, e a razão com ele divide por zero
- Nem toda escola de `schools` tem registro aqui
