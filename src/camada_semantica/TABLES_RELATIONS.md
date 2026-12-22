# Relações entre Tabelas

Diagramas, caminhos de join e armadilhas relacionais.

O detalhamento de coluna e de valor está em `table_schemas/`. Aqui ficam os
**caminhos** entre as tabelas.

---

## financial

```
                    ┌──────────┐
                    │  client  │  client_id (PK)
                    └────┬─────┘
                         │ client_id
                         ▼
   ┌──────────┐    ┌──────────┐    ┌──────────┐
   │  card    │◄───│   disp   │───►│ account  │  account_id (PK)
   │ card_id  │    │ disp_id  │    └────┬─────┘
   └──────────┘    └──────────┘         │
                    (ponte)             │ account_id
                                        ▼
              ┌─────────────┬───────────┼───────────┐
              ▼             ▼           ▼           ▼
        ┌──────────┐  ┌──────────┐ ┌────────┐ ┌──────────┐
        │   loan   │  │  trans   │ │ order  │ │ district │
        └──────────┘  └──────────┘ └────────┘ └──────────┘
                                                  ▲
                                        district_id (FK em account)
```

### Caminhos de join frequentes

**Cliente → Conta** (sempre via `disp`)
```sql
FROM client AS c
JOIN disp  AS d ON c.client_id  = d.client_id
JOIN account AS a ON d.account_id = a.account_id
```
**⚠️ Não existe FK direta cliente → conta.** O `disp` é obrigatório. O campo
`disp.type` indica o papel (`OWNER`, `USER`, `DISPONENT`).

**Conta → Região**
```sql
FROM account AS a
JOIN district AS d ON a.district_id = d.district_id
```
**⚠️ Atenção:** `client` **também** tem `district_id` (região onde o cliente mora).
As duas podem divergir — a pergunta define qual usar.

**Conta → Transações / Empréstimos**
```sql
JOIN loan  AS l ON a.account_id = l.account_id
JOIN trans AS t ON a.account_id = t.account_id
```

### Armadilhas relacionais

1. **Contagem inflada por join** — `account → loan` e `account → trans` são 1:N.
   Para contar **contas**, usar `COUNT(DISTINCT account_id)`.
2. **Duas fontes de região** — `client.district_id` (moradia) vs. `account.district_id`
   (agência). Não são intercambiáveis.
3. **`card` não liga direto a `account`** — passa por `disp`.

---

## california_schools

```
        ┌──────────┐
        │ schools  │  CDSCode (PK)
        └────┬─────┘
             │ CDSCode
     ┌───────┴────────┐
     ▼                ▼
┌──────────┐   ┌────────────┐
│   frpm   │   │ satscores  │
│ CDSCode  │   │ cds (FK)   │
└──────────┘   └────────────┘
```

**⚠️ A coluna de join tem nome diferente:** em `schools` e `frpm` é `CDSCode`;
em `satscores` é `cds`. São o mesmo identificador.

**⚠️ Os nomes de coluna diferem entre tabelas:**

| Informação | `schools` | `frpm` | `satscores` |
|---|---|---|---|
| Código da escola | `CDSCode` | `CDSCode` | `cds` |
| **Nome da escola** | **`School`** | **`School Name`** | **`sname`** |
| Nome do distrito | `District` | `District Name` | `dname` |
| Nome do condado | `County` | `County Name` | `cname` |

O mesmo dado tem **três nomes diferentes** conforme a tabela. Confundir causa
erro de coluna inexistente.

**⚠️ Cobertura desigual:**
- `schools`: 17.686 registros
- `frpm`: ~9.986 com matrícula > 0
- `satscores`: **não cobre todas as escolas** (só as que têm resultado de SAT)

Um `INNER JOIN` com `satscores` **descarta escolas silenciosamente**. Se a pergunta
não exige dados de SAT, usar `LEFT JOIN` — ou não incluir a tabela.

### Caminhos de join

```sql
-- Escola + indicador socioeconômico
FROM schools AS s
JOIN frpm AS f ON s.CDSCode = f.CDSCode

-- Escola + SAT (cuidado com a cobertura)
FROM schools AS s
LEFT JOIN satscores AS sa ON s.CDSCode = sa.cds
```

### Armadilhas relacionais

1. **Nome da coluna de join difere** (`CDSCode` vs. `cds`).
2. **Nomes de coluna têm espaços e parênteses** — exigem aspas duplas em SQL
   (`"Enrollment (K-12)"`). Sem aspas, o SQL falha.
3. **Cobertura desigual de `satscores`** — INNER JOIN reduz o resultado.

---

**Last Updated**: 2026-10-13
**Schema Version**: 2.0
