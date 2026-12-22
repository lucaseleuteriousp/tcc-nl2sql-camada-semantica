# Exemplos de Query — financial

SQLs prontos cobrindo os casos de uso mais comuns. Usar como base, adaptando
os filtros à pergunta.

**Last Updated**: 2026-09-10 | **Schema Version**: 1.0

---

### 1. Contas por região

```sql
SELECT d.A3 AS regiao, COUNT(*) AS total_contas
FROM account AS a
JOIN district AS d ON a.district_id = d.district_id
GROUP BY d.A3
ORDER BY total_contas DESC;
```
> `A3` = região. Sem a documentação, impossível saber.

---

### 2. Clientes com empréstimo

```sql
SELECT DISTINCT c.client_id
FROM client AS c
JOIN disp AS d ON c.client_id = d.client_id
JOIN loan AS l ON d.account_id = l.account_id;
```
> `DISTINCT` é essencial: um cliente pode ter várias contas e vários empréstimos.

---

### 3. Taxa de inadimplência

```sql
SELECT
  SUM(CASE WHEN status IN ('B','D') THEN 1 ELSE 0 END) * 1.0 / COUNT(*) AS taxa
FROM loan
WHERE status IN ('A','B','C','D');
```
> `'C'` = em andamento, **não** é inadimplência. `'D'` = inadimplente.

---

### 4. Contas com emissão após transação

```sql
SELECT COUNT(*) AS total
FROM account
WHERE frequency = 'POPLATEK PO OBRATU';
```
> Valor em tcheco. Comparar com texto em inglês retorna vazio, sem erro.

---

### 5. Saldo médio por região

```sql
SELECT d.A3 AS regiao, AVG(t.balance) AS saldo_medio
FROM trans AS t
JOIN account AS a ON t.account_id = a.account_id
JOIN district AS d ON a.district_id = d.district_id
GROUP BY d.A3;
```
> `balance` é o saldo **após** a transação — não somar (ver M-não-aditiva).

---

### 6. Movimentação por tipo de operação

```sql
SELECT type, COUNT(*) AS qtd, SUM(amount) AS total
FROM trans
GROUP BY type;
```
> Três valores: `PRIJEM` (crédito), `VYDAJ` (débito), `VYBER` (saque).

---

### 7. Clientes por faixa de salário da região

```sql
SELECT
  CASE
    WHEN d.A11 < 8000  THEN 'baixo'
    WHEN d.A11 < 11000 THEN 'medio'
    ELSE 'alto'
  END AS faixa_salario,
  COUNT(DISTINCT c.client_id) AS clientes
FROM client AS c
JOIN district AS d ON c.district_id = d.district_id
GROUP BY 1;
```
> `A11` = salário médio da região. `client.district_id` = região de moradia
> (diferente de `account.district_id`).

---

### 8. Empréstimos ativos com valor acima da média

```sql
SELECT loan_id, amount, duration, status
FROM loan
WHERE status = 'C'
  AND amount > (SELECT AVG(amount) FROM loan);
```
