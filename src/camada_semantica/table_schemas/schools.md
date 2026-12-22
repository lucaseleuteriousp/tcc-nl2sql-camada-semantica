# schools

**Tipo:** Dimensão · **Grão:** uma linha por escola · **Chave:** `CDSCode`

## Propósito

Cadastro das escolas da Califórnia: identificação, localização, situação
administrativa, tipo de operação e dados de contato.

## Colunas de identificação e localização

| Coluna | Significado | Observação |
|---|---|---|
| `CDSCode` | **código da escola** | chave, 14 dígitos |
| `School` | nome da escola | **atenção**: em `frpm` chama-se `School Name` |
| `District` | nome do distrito escolar | em `frpm`: `District Name` |
| `County` | nome do condado | em `frpm`: `County Name` |
| `City` | cidade | |
| `State` | estado | sempre `'CA'` |
| `Zip` | CEP | |
| `Street`, `StreetAbr` | endereço | |
| `Phone` | telefone | |

## Colunas de classificação

| Coluna | Significado | Valores |
|---|---|---|
| `StatusType` | **situação da escola** | ver abaixo |
| `FundingType` | **modelo de financiamento** | ver abaixo |
| `EdOpsCode` | **tipo de operação (sigla)** | ver abaixo |
| `EdOpsName` | **tipo de operação (nome)** | ver abaixo |
| `DOC` | código do tipo de documento | `00`, `02`, `03`, `31`, `34`, `42`, `52`, `54`, `56`, `58`, `98`, `99` |
| `DOCType` | descrição do tipo de documento | ex.: `Community College District` |
| `Charter` | escola charter | `1`/`0` |
| `OpenDate`, `ClosedDate` | abertura e fechamento | `YYYY-MM-DD` |
| `AdmFName1`, `AdmLName1` | nome do administrador | |

## Valores de `StatusType`

| Valor | Significado |
|---|---|
| `Active` | em funcionamento |
| `Closed` | **fechada** |
| `Merged` | incorporada a outra |
| `Pending` | situação pendente |

> ⚠️ Para perguntas sobre "escolas que fecharam", use `StatusType = 'Closed'`.
> O ano do fechamento está em `ClosedDate`, não em `StatusType`.

## Valores de `FundingType`

| Valor |
|---|
| `Directly funded` |
| `Locally funded` |
| `Not in CS funding model` |
| *(nulo)* |

## Valores de `EdOpsCode` e `EdOpsName`

**São a mesma informação em duas formas** — a sigla e o nome por extenso. As
perguntas usam uma ou outra, e é preciso saber o par:

| `EdOpsCode` | `EdOpsName` |
|---|---|
| `TRAD` | Traditional |
| `CON` | **Continuation School** |
| `COMM` | County Community School |
| `COMMDAY` | Community Day School |
| `ALTSOC` | Alternative School of Choice |
| `JUV` | Juvenile Court School |
| `OPP` | Opportunity School |
| `SPEC` | Special Education School |
| `SPECON` | Special Education School (continuação) |
| `SSS` | State Special School |
| `HOMHOS` | Home and Hospital |
| `ROP` | Regional Occupational Program |
| `YTH` | Youth Authority |

> ⚠️ **`EdOpsCode = 'CON'` e `EdOpsName = 'Continuation School'` são a mesma
> escola.** Uma pergunta pode usar a sigla ou o nome; a consulta precisa escolher
> a coluna correspondente, ou cobrir as duas. Filtrar `EdOpsName = 'CON'` retorna
> vazio sem erro.

> ⚠️ Os dois campos têm valores nulos em parte das escolas.

## Notas de qualidade

- 17.686 escolas cadastradas
- Muitos campos de contato estão incompletos ou marcados como redundantes
  (`MailStrAbr`, `AdmFName2`, `AdmFName3`, `AdmEmail3`)
- `CDSCode` é o identificador que liga a `frpm`; em `satscores` a coluna
  equivalente chama-se `cds`
