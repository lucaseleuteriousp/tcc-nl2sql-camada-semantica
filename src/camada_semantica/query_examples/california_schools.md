# Exemplos de Query — california_schools

**Last Updated**: 2026-09-10 | **Schema Version**: 1.0

---

### 1. Taxa de elegibilidade a refeição gratuita (K-12)

```sql
SELECT
  "School Name",
  "Free Meal Count (K-12)" * 1.0 / "Enrollment (K-12)" AS eligible_free_rate
FROM frpm
WHERE "Enrollment (K-12)" > 0
ORDER BY eligible_free_rate DESC;
```
> A taxa **não existe como coluna** — precisa ser calculada.
> Dividir por zero retorna NULL; filtrar `Enrollment > 0` evita isso.

---

### 2. Taxa FRPM (gratuita + preço reduzido)

```sql
SELECT
  "School Name",
  "FRPM Count (K-12)" * 1.0 / "Enrollment (K-12)" AS frpm_rate
FROM frpm
WHERE "Enrollment (K-12)" > 0;
```
> **Diferente** da taxa de refeição gratuita. FRPM inclui a faixa de preço reduzido.

---

### 3. Escolas charter

```sql
SELECT "School Name", "District Name", "Enrollment (K-12)"
FROM frpm
WHERE "Charter School (Y/N)" = 1;
```
> Usa `1`, não `'Y'` — apesar do nome da coluna.

---

### 4. Escolas com melhor desempenho em matemática

```sql
SELECT sa.sname, sa.AvgScrMath, sa.NumTstTakr
FROM satscores AS sa
WHERE sa.AvgScrMath IS NOT NULL
ORDER BY sa.AvgScrMath DESC
LIMIT 10;
```
> ⚠️ `satscores` tem o nome da escola em **`sname`** (não `School Name`).
> Se não precisar cruzar com `schools`, nem faça o join.

Se precisar cruzar:
```sql
SELECT s.School, sa.AvgScrMath
FROM schools AS s
JOIN satscores AS sa ON s.CDSCode = sa.cds
WHERE sa.AvgScrMath IS NOT NULL;
```
> `schools.School` (não `School Name`). `INNER JOIN` descarta escolas sem SAT.

---

### 5. Contagem de alunos por condado

```sql
SELECT "County Name", SUM("Enrollment (K-12)") AS total_alunos
FROM frpm
GROUP BY "County Name"
ORDER BY total_alunos DESC;
```

---

### 6. Escolas sem dados de SAT

```sql
SELECT s.School
FROM schools AS s
LEFT JOIN satscores AS sa ON s.CDSCode = sa.cds
WHERE sa.cds IS NULL;
```
> Caso de uso que exige `LEFT JOIN` — a ausência é a informação.
> Coluna em `schools` é `School`, não `"School Name"`.

---

### 7. Comparação entre charter e não-charter

```sql
SELECT
  CASE WHEN "Charter School (Y/N)" = 1 THEN 'charter' ELSE 'nao-charter' END AS tipo,
  COUNT(*) AS escolas,
  AVG("Free Meal Count (K-12)" * 1.0 / NULLIF("Enrollment (K-12)", 0)) AS media_taxa
FROM frpm
WHERE "Enrollment (K-12)" > 0
GROUP BY 1;
```
> `NULLIF` evita divisão por zero de forma idiomática.
