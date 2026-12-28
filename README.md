# Voos de Campo Grande: ANAC → Salesforce → Oracle

Projeto de integração de dados com **Salesforce e SOQL**. Os voos de Campo Grande (aeroporto SBCG) da base pública da ANAC são preparados em Python, carregados no Salesforce, consultados com SOQL e extraídos para o Oracle, com conferência dos números em cada etapa.

```
ANAC (VRA, CSV)
   │  python/prepara_dados.py        recorte, limpeza, fuso, checagens
   ▼
data/processed/*.csv
   │  Assistente de importação       upsert pela chave do voo
   ▼
Salesforce (Account, Aeroporto__c, Voo__c)
   │  python/extrai_salesforce.py    SOQL pelo Salesforce CLI, checagens
   ▼
Oracle (tabela VOOS)                 reconciliação Salesforce × Oracle
```

## Stack

- **Python** (pandas, oracledb): preparação, extração e checagens
- **Salesforce Developer Edition**: objetos personalizados, relacionamentos de pesquisa, campo de fórmula, ID externo
- **SOQL**: consultas com relacionamentos (`__r`), agregação, funções de data e fuso
- **Salesforce CLI** (`sf`): login no navegador e execução das consultas, sem senha nem token no código
- **Oracle Database 23ai Free** e **SQL Developer para VS Code**

## Os dados

**Voo Regular Ativo (VRA)**, da ANAC: um registro por voo das empresas de transporte aéreo regular, com horários previstos e reais e a situação do voo. Atualizado todo mês, sem dados pessoais. O cadastro de **aeródromos públicos**, também da ANAC, traz o nome, a cidade e a UF de cada aeroporto.

| | Setembro/2026 | Outubro/2026 | Total |
| --- | --- | --- | --- |
| Voos no Brasil | 85.838 | 87.130 | |
| Voos de ou para SBCG | 922 | 926 | **1.848** |
| Realizados | 904 | 921 | 1.825 |
| Cancelados | 18 | 5 | 23 |
| Sem horário previsto (voos extras) | 16 | 7 | 23 |

**Por que só Campo Grande:** o Developer Edition do Salesforce tem 5 MB de armazenamento, cerca de 2.500 registros. Dois meses de SBCG cabem com folga.

## O modelo no Salesforce

| Objeto | Tipo | Registros | Chave (ID externo) |
| --- | --- | --- | --- |
| `Account` (companhia aérea) | Padrão | 4 | `Codigo_ICAO__c` (GLO, AZU, TAM, LAP) |
| `Aeroporto__c` | Personalizado | 13 | `Codigo_ICAO__c` (SBCG, SBGR...) |
| `Voo__c` | Personalizado | 1.848 | `Chave_do_voo__c` |

O `Voo__c` tem três relacionamentos de pesquisa (`Companhia__c` → Account, `Origem__c` e `Destino__c` → Aeroporto) e um campo de fórmula com o atraso na partida, em minutos. Os campos estão em [`docs/modelo_salesforce.md`](docs/modelo_salesforce.md).

## As etapas

1. **Preparação** ([`python/prepara_dados.py`](python/prepara_dados.py)): recorta os voos de SBCG, corrige horários com fração de segundo, monta a chave de cada voo, converte os horários de Brasília para UTC, inclui os aeroportos estrangeiros e para com erro se encontrar chave repetida, cancelado com horário real ou aeroporto e companhia desconhecidos.
2. **Carga no Salesforce**: pelo Assistente de importação de dados, nesta ordem: companhias, aeroportos e voos. Os voos fazem a ligação pela sigla ICAO, graças ao ID externo.
3. **Carga incremental**: setembro entrou primeiro, e outubro depois, como **upsert** pela `Chave_do_voo__c`. A segunda importação de setembro (feita para corrigir o fuso) atualizou os 922 voos sem duplicar nenhum.
4. **Extração para o Oracle** ([`python/extrai_salesforce.py`](python/extrai_salesforce.py)): busca os voos por SOQL, confere chaves, ligações e a fórmula do atraso, grava na tabela `VOOS` e compara Salesforce e Oracle. Se a reconciliação falhar, nada é gravado.

## Resultados das conferências

| Conferência | Arquivo de origem | Salesforce | Oracle |
| --- | --- | --- | --- |
| Total de voos | 1.848 | 1.848 | 1.848 |
| Companhia × situação (7 combinações) | igual | igual | igual |
| Atraso calculado × fórmula do Salesforce | | 1.848 de 1.848 conferem | |
| Atraso médio por companhia | igual | | igual |

**Atraso na partida, voos realizados com horário previsto (set. e out./2026):**

| Companhia | Voos | Atraso médio | Mais de 15 min |
| --- | --- | --- | --- |
| Gol | 489 | 10,2 min | 21,7% |
| LATAM | 808 | 9,2 min | 25,1% |
| Azul | 505 | 6,0 min | 14,1% |

A Gol tem a maior média, mas a LATAM tem a maior proporção de voos com mais de 15 minutos de atraso: a média é puxada por poucos atrasos grandes, e a proporção mostra a frequência.

## Problemas encontrados

Seis problemas reais apareceram durante o projeto, todos registrados em [`docs/problemas_encontrados.md`](docs/problemas_encontrados.md). Os principais:

- **Fuso horário:** o VRA não informa o fuso. O Salesforce gravou os horários como UTC, 3 horas adiantados. A conferência de um voo pegou o erro, e o script passou a converter de Brasília para UTC.
- **Aeroportos sobrescritos:** um erro no script fazia os aeroportos estrangeiros substituírem linhas existentes. Faltavam 2 dos 13. A correção ganhou uma checagem de reconciliação.
- **Token mascarado:** o Salesforce CLI não entrega mais o token de acesso a outros programas. O script passou a executar o SOQL pelo próprio CLI, o que também é mais seguro.

## Como rodar

```
pip install -r requirements.txt

# 1. Baixar em data/raw: VRA_202609.csv, VRA_202610.csv e AerodromosPublicos.csv
#    (sistemas.anac.gov.br/dadosabertos)
python python/prepara_dados.py

# 2. Criar os objetos no Salesforce (docs/modelo_salesforce.md) e importar
#    data/processed/companhias.csv, aeroportos.csv, voos_202609.csv e voos_202610.csv

# 3. Oracle: rodar sql/01_criar_usuario_voos.sql (SYSTEM) e sql/02_tabela_voos.sql (VOOS)

# 4. Extração
sf org login web --alias voos
python python/extrai_salesforce.py
```

As consultas de análise estão em [`sql/03_analises.sql`](sql/03_analises.sql), e as consultas SOQL em [`docs/consultas_soql.md`](docs/consultas_soql.md).

## Próximos passos

- Extração incremental, buscando só os voos alterados desde a última execução (`WHERE LastModifiedDate > ...`)
- Carga de novembro mantendo só os dois últimos meses, por causa do limite de 5 MB
- Versionar o modelo do Salesforce como metadados (`sf project retrieve start`)
