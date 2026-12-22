# Índice de Tabelas — Recorte BIRD

Visão geral dos bancos do recorte experimental. **Ponto de entrada da camada
semântica:** comece por aqui para localizar a tabela, e consulte o schema dela
para o detalhamento de coluna e de valor.

**Domínios:** `financial`, `california_schools`
**Fonte:** BIRD dev (versão `dev_20240627`)

---

## financial

Banco de uma instituição financeira tcheca (dados de 1993–1998). Modelo
relacional normalizado em 8 tabelas.

| Tabela | Papel | Grão | Chave | Quando usar |
|---|---|---|---|---|
| `district` | Dimensão | distrito | `district_id` | Região, salário, desemprego, criminalidade |
| `account` | Fato | conta | `account_id` | Contas, abertura, periodicidade de extrato |
| `client` | Dimensão | cliente | `client_id` | Gênero, nascimento, moradia |
| `disp` | Ponte | vínculo | `disp_id` | Papel do cliente na conta; **caminho obrigatório** |
| `loan` | Fato | empréstimo | `loan_id` | Empréstimos, inadimplência |
| `trans` | Fato | transação | `trans_id` | Movimentação, saldo, tipo de operação |
| `card` | Dimensão | cartão | `card_id` | Cartões por categoria |
| `order` | Fato | ordem | `order_id` | Ordens permanentes de pagamento |

**Schemas detalhados:** `table_schemas/district.md`, `account.md`, `client.md`,
`disp.md`, `loan.md`, `trans.md`, `card.md`, `order.md`

**Relações centrais:**
```
client ──1:N──> disp ──N:1──> account
account ──N:1──> district
account ──1:N──> loan
account ──1:N──> trans
account ──1:N──> order
disp ──1:N──> card
```

**Onde a maioria dos erros acontece:**
- `district.A3` (região) tem capitalização irregular — `'Prague'` maiúsculo, o
  resto minúsculo
- `account.frequency` guarda valores em **tcheco**
- `loan.status` é char único, e `'C'` **não** é inadimplência
- `trans.balance` **não é aditivo** — é saldo após a transação
- Não existe FK direta `client → account`; o `disp` é obrigatório

---

## california_schools

Dados públicos de escolas da Califórnia (ano letivo 2018–2019). 3 tabelas.

| Tabela | Papel | Grão | Chave | Quando usar |
|---|---|---|---|---|
| `schools` | Dimensão | escola | `CDSCode` | Cadastro, situação, tipo de operação, localização |
| `frpm` | Fato | escola | `CDSCode` | Elegibilidade a refeição, matrícula |
| `satscores` | Fato | escola ou distrito | `cds` | Desempenho no SAT |

**Schemas detalhados:** `table_schemas/schools.md`, `frpm.md`, `satscores.md`

**Relações:**
```
schools ──1:1──> frpm      (por CDSCode)
schools ──1:1──> satscores (por CDSCode = cds, quando existir)
```

**Onde a maioria dos erros acontece:**
- A coluna de join muda de nome: `CDSCode` em `schools` e `frpm`, **`cds`** em
  `satscores`
- O nome da escola muda de tabela para tabela: `School`, `School Name`, `sname`
- `"Charter School (Y/N)"` usa **1/0**, não `'Y'`/`'N'`
- `satscores` **não cobre todas as escolas** — `INNER JOIN` descarta silenciosamente
- `schools.EdOpsCode` e `schools.EdOpsName` são a **mesma informação** em sigla e
  por extenso
- Colunas com espaço e parêntese exigem aspas duplas

---

## Como navegar

1. Localize a tabela nesta página
2. Abra o schema dela em `table_schemas/` para ver as colunas e os **valores exatos**
3. Consulte `BUSINESS_RULES.md` para as métricas e as restrições que atravessam
   tabelas
4. Use `TABLES_RELATIONS.md` para os caminhos de join

---

**Last Updated**: 2026-10-13
**Schema Version**: 2.0
