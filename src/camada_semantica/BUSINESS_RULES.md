# Regras de Negócio e Métricas Canônicas

**Este é o componente central da camada semântica.** Contém as definições formais
que um agente precisa para gerar SQL correto — e as armadilhas que causam erro
quando ausentes.

O detalhamento de coluna está em `table_schemas/`, um arquivo por tabela. Aqui
ficam as **regras que atravessam tabelas** e as **métricas de negócio**.

---

## Processos de negócio

Entender o processo é o que permite escolher a coluna certa. As perguntas de
negócio raramente nomeiam colunas; nomeiam **etapas do processo**.

### Abertura de conta

Um cliente procura a agência, abre uma conta, e pode vincular-se a ela de duas
formas: como **titular** (`disp.type = 'OWNER'`) ou como **disponente**
(`disp.type = 'DISPONENT'`), que tem permissão de movimentar sem ser dono.

O **distrito da conta** (`account.district_id`) é onde fica a **agência**. O
**distrito do cliente** (`client.district_id`) é onde ele **mora**. São coisas
diferentes, e perguntas sobre "onde" precisam ser lidas com atenção.

### Emissão de extrato

Cada conta tem uma **periodicidade de extrato** (`account.frequency`): mensal,
semanal, ou **após transação**. "Emissão após transação" é o valor
`'POPLATEK PO OBRATU'`, e é o menos frequente dos três (93 contas).

### Movimentação

Toda movimentação gera uma linha em `trans`. O sentido está em `trans.type`
(crédito, débito, saque) e o modo em `trans.operation` (transferência, depósito,
saque com cartão). A categoria, quando existe, está em `trans.k_symbol`.

### Empréstimo

O empréstimo é concedido a uma **conta**, não a um cliente. O contrato tem um
desfecho (`loan.status`), e a inadimplência é uma leitura sobre esse desfecho.

### Cartão

O cartão é emitido para um **vínculo** (`disp`), não diretamente para a conta. A
categoria (`classic`, `gold`, `junior`) define o produto.

---

## Métricas e cálculos

### financial

#### M1 — Taxa de inadimplência de empréstimos

**Definição:** proporção de contratos encerrados que terminaram com problema.

```
inadimplentes = status IN ('B','D')
base          = status IN ('A','B','C','D')
taxa          = COUNT(inadimplentes) / COUNT(base)
```

**⚠️ Armadilha:** `status` é **char único maiúsculo**. `'C'` é contrato **em
andamento**, não inadimplência — e é o valor mais frequente (403 de 682). Incluí-lo
como problema inverte o número.

#### M2 — Emissão após transação

**Definição:** conta cujo extrato é emitido por solicitação posterior a uma
transação.

**⚠️ Armadilha:** o valor está em **tcheco**. `frequency = 'POPLATEK PO OBRATU'`.
Os três valores de `frequency`:

| Valor | Significado |
|---|---|
| `'POPLATEK MESICNE'` | mensal |
| `'POPLATEK TYDNE'` | semanal |
| `'POPLATEK PO OBRATU'` | **após transação** |

Comparar com texto em inglês retorna vazio sem erro.

#### M3 — Elegibilidade para empréstimo

**Definição:** conta que possui ao menos um registro em `loan`.

**⚠️ Armadilha:** o join `account → loan` é 1:N. Contar linhas de `loan` **infla**
o resultado (uma conta pode ter vários empréstimos). Usar
`COUNT(DISTINCT account_id)`.

#### M4 — Região e indicadores socioeconômicos

**Definição:** a região vem de `district.A3`; salário médio de `district.A11`;
desemprego de `A12`/`A13`; criminalidade de `A15`/`A16`.

**⚠️ Armadilha central do domínio.** As colunas de `district` são códigos
`A2`–`A16` cujo significado só existe na documentação. O detalhamento está em
`table_schemas/district.md`.

**⚠️ A capitalização de `A3` é irregular:** `'Prague'` é capitalizado, e todas as
regiões da Boêmia e Morávia são minúsculas (`'north Bohemia'`, `'south Moravia'`).
A pergunta formula naturalmente com maiúscula, e a comparação é sensível a caixa.

#### M5 — Direção e modo da transação

**Definição:** `trans.type` indica o sentido; `trans.operation`, o modo.

**⚠️ Armadilha:** `type` tem **três** valores, não dois:

| Valor | Significado |
|---|---|
| `'PRIJEM'` | crédito (entrada) |
| `'VYDAJ'` | débito (saída) |
| `'VYBER'` | **saque** |

Tratar `'VYBER'` como sinônimo de `'VYDAJ'`, ou ignorá-lo, distorce qualquer
soma de movimentação. São operações distintas.

#### M6 — Taxa de elegibilidade a refeição gratuita

**Definição:** proporção de alunos elegíveis a refeição gratuita na matrícula.

```
free meal rate (K-12)    = "Free Meal Count (K-12)"    / "Enrollment (K-12)"
free meal rate (5-17)    = "Free Meal Count (Ages 5-17)" / "Enrollment (Ages 5-17)"
```

**⚠️ Armadilha dupla:**

**(a) Existe coluna pronta, mas a taxa costuma ser pedida como razão.** A tabela
tem `Percent (%) Eligible Free (K-12)`, já calculado. Quando a pergunta descreve
a fórmula, calcule a partir das contagens.

**(b) Duas variantes que não podem ser misturadas:** K-12 e Ages 5-17 têm
contagens e matrículas próprias.

#### M7 — Taxa FRPM

```
frpm rate = "FRPM Count (K-12)" / "Enrollment (K-12)"
```

**⚠️ FRPM não é refeição gratuita.** FRPM (free **or reduced-price**) inclui a
faixa de preço reduzido e é sempre maior. Confundir as duas produz número
plausível e errado.

#### M8 — Escola charter

**Definição:** `"Charter School (Y/N)" = 1` em `frpm`, ou `schools.Charter = 1`.

**⚠️ Armadilha:** a coluna usa **1/0**, não `'Y'`/`'N'` — apesar do nome sugerir
o contrário.

#### M9 — Contagem de alunos por série

**⚠️ Armadilha:** `GSserved` e `GSoffered` são **faixas em texto** (`"K-12"`,
`"9-12"`), não números. Não aceitam comparação numérica. Para contagem por série,
usar as colunas de contagem dedicadas.

---

## Restrições e validações

Regras que se aplicam independentemente da pergunta. As marcadas **CRÍTICA** são
as que produzem erro silencioso — a consulta executa e devolve resultado errado.

### R1 — Contagem após join 1:N (CRÍTICA)

`account → loan`, `account → trans`, `account → order` e `disp → card` são
relações 1:N. Contar linhas após o join conta **ocorrências**, não entidades.
Para contar contas ou clientes, usar `COUNT(DISTINCT <id>)`.

### R2 — `balance` não é aditivo (CRÍTICA)

`trans.balance` é o **saldo após a transação**, um valor de estado. Somar saldos
não tem significado. Para total movimentado, usar `trans.amount`.

### R3 — Duas fontes de região (CRÍTICA)

`account.district_id` é a agência; `client.district_id` é a moradia. A pergunta
define qual. As duas podem divergir para o mesmo cliente.

### R4 — Caminho obrigatório pelo `disp`

Não existe FK direta entre `client` e `account`, nem entre `card` e `account`. O
caminho é sempre `client → disp → account` e `card → disp → account`.

### R5 — Cobertura desigual de `satscores` (CRÍTICA)

`satscores` não cobre todas as escolas. `INNER JOIN` descarta escolas sem
resultado de SAT **silenciosamente**. Decidir conforme a pergunta:
`INNER JOIN` se exige o dado, `LEFT JOIN` + filtro de nulo se exige a ausência.

### R6 — `rtype` em `satscores`

Sem filtrar `rtype = 'S'`, a consulta mistura registros de escola e de distrito,
e as contagens saem infladas.

### R7 — Nomes de coluna com espaço exigem aspas

Colunas de `frpm` como `"Enrollment (K-12)"` precisam de aspas duplas em SQL. Sem
elas, a consulta falha com erro de sintaxe.

### R8 — Divisão por zero

`Enrollment` e `NumTstTakr` podem ser zero. Dividir retorna nulo e a linha
desaparece do resultado. Filtrar `> 0` antes de dividir.

### R9 — Valores em tcheco

Colunas categóricas de `financial` guardam abreviaturas em tcheco
(`frequency`, `type`, `operation`, `k_symbol`, `status`). Os valores exatos estão
em `table_schemas/`. Comparar com texto em inglês retorna vazio **sem erro**.

### R10 — `status` de empréstimo

`'A'` é contrato **encerrado sem problema**, não "aprovado" nem "ativo". `'C'` é
o único em andamento.

---

## Valores de status e enumerações

Consolidado das colunas categóricas. O detalhamento por tabela está em
`table_schemas/`.

### financial

| Tabela.coluna | Valores exatos |
|---|---|
| `loan.status` | `'A'` encerrado s/ problema · `'B'` encerrado c/ problema · `'C'` em andamento · `'D'` inadimplente |
| `account.frequency` | `'POPLATEK MESICNE'` · `'POPLATEK TYDNE'` · `'POPLATEK PO OBRATU'` |
| `disp.type` | `'OWNER'` · `'DISPONENT'` |
| `client.gender` | `'F'` · `'M'` |
| `card.type` | `'classic'` · `'gold'` · `'junior'` |
| `trans.type` | `'PRIJEM'` crédito · `'VYDAJ'` débito · `'VYBER'` saque |
| `trans.operation` | `'VYBER KARTOU'` · `'VKLAD'` · `'PREVOD Z UCTU'` · `'PREVOD NA UCET'` · `'VYBER'` |
| `trans.k_symbol` | `'POJISTNE'` · `'SIPO'` · `'LEASING'` · `'UVER'` · `'DUCHOD'` · `'UROK'` · `'SANKC. UROK'` · `'SLUZBY'` |
| `district.A3` | `'Prague'` · `'central Bohemia'` · `'east Bohemia'` · `'north Bohemia'` · `'north Moravia'` · `'south Bohemia'` · `'south Moravia'` · `'west Bohemia'` |

### california_schools

| Tabela.coluna | Valores exatos |
|---|---|
| `schools.StatusType` | `'Active'` · `'Closed'` · `'Merged'` · `'Pending'` |
| `schools.FundingType` | `'Directly funded'` · `'Locally funded'` · `'Not in CS funding model'` |
| `schools.EdOpsCode` | `'TRAD'` · `'CON'` · `'COMM'` · `'COMMDAY'` · `'ALTSOC'` · `'JUV'` · `'OPP'` · `'SPEC'` · `'SSS'` · `'ROP'` · `'YTH'` |
| `schools.EdOpsName` | `'Traditional'` · `'Continuation School'` · `'County Community School'` · `'Community Day School'` · `'Alternative School of Choice'` · `'Juvenile Court School'` · `'Opportunity School'` · `'Special Education School'` · `'State Special School'` |
| `frpm."Charter School (Y/N)"` | `1` · `0` |
| `satscores.rtype` | `'S'` escola · `'D'` distrito |

> ⚠️ **`EdOpsCode` e `EdOpsName` são a mesma informação em duas formas.** `'CON'`
> e `'Continuation School'` designam a mesma escola. A pergunta usa uma ou outra,
> e a consulta precisa escolher a coluna certa.

---

## Regras temporais

- O domínio `financial` cobre **1993 a 1998**. Perguntas com ano fora dessa faixa
  não têm resposta.
- `trans.date` e `loan.date` são datas completas (`YYYY-MM-DD`); filtrar por ano
  exige extrair o ano ou usar intervalo.
- `client.birth_date` é **texto no formato `YYMMDD`**, não data. Comparações
  diretas com data não funcionam; ordenar funciona, porque o formato é
  lexicograficamente ordenável dentro do mesmo século.
- "Cliente mais velho" = **menor** `birth_date`. Perguntas sobre idade invertem a
  direção da ordenação, e é erro frequente.
- `schools.OpenDate` e `ClosedDate` datam a abertura e o fechamento. A pergunta
  sobre "escolas que fecharam em 1989" usa `ClosedDate`, não `StatusType`.

---

## Como o agente deve usar esta documentação

1. **Identificar a métrica ou o processo** — qual indicador a pergunta pede?
2. **Verificar se está aqui** — se não estiver, **parar e avisar**, não inventar
3. **Consultar o schema da tabela** — os valores exatos estão em `table_schemas/`
4. **Conferir as restrições** — sobretudo as marcadas CRÍTICA
5. **Ler as armadilhas** da métrica antes de escrever a consulta

---

**Last Updated**: 2026-10-13
**Schema Version**: 2.0
