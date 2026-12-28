# Voos de Campo Grande: ANAC → Salesforce → Oracle

Projeto desenvolvido para praticar integração de dados com **Python, Salesforce (SOQL) e Oracle**. O fluxo utiliza os dados públicos de voos da ANAC (filtrados para Campo Grande - SBCG), trata os arquivos em Python, carrega no Salesforce, consulta com SOQL e extrai tudo para um banco Oracle, com conferência dos números em cada etapa.

## Como funciona o fluxo

```
ANAC (VRA, CSV)
   │  python/prepara_dados.py        limpeza, fuso horário e verificações
   ▼
data/processed/*.csv
   │  Assistente de importação       upsert pela chave do voo
   ▼
Salesforce (Account, Aeroporto__c, Voo__c)
   │  python/extrai_salesforce.py    SOQL via CLI e verificações
   ▼
Oracle (tabela VOOS)                 comparação Salesforce × Oracle
```

## Ferramentas utilizadas

- **Python** (`pandas`, `oracledb`): preparação, extração e validação dos dados.
- **Salesforce Developer Edition**: objetos personalizados, relacionamentos de pesquisa, campo de fórmula e ID externo.
- **SOQL**: consultas no Salesforce com relacionamentos (`__r`), agregação, datas e fuso horário.
- **Salesforce CLI** (`sf`): autenticação pelo navegador e execução das consultas sem senha ou token no código.
- **Oracle Database 23ai Free** e **SQL Developer para VS Code**.

## Sobre os dados

Foi utilizada a base **Voo Regular Ativo (VRA)** da ANAC (que registra os voos com horários previstos, reais e situação) junto ao cadastro de **aeródromos públicos** (com nome, cidade e UF de cada aeroporto).

| | Setembro/2026 | Outubro/2026 | Total |
| --- | --- | --- | --- |
| Voos no Brasil | 85.838 | 87.130 | |
| Voos de/para Campo Grande (SBCG) | 922 | 926 | **1.848** |
| Realizados | 904 | 921 | 1.825 |
| Cancelados | 18 | 5 | 23 |
| Sem horário previsto (voos extras) | 16 | 7 | 23 |

**Por que apenas Campo Grande?** A conta gratuita (Developer Edition) do Salesforce tem limite de 5 MB de armazenamento (cerca de 2.500 registros). Dois meses de dados de SBCG ficam dentro desse limite.

## Objetos no Salesforce

| Objeto | Tipo | Registros | Chave (ID externo) |
| --- | --- | --- | --- |
| `Account` (companhia aérea) | Padrão | 4 | `Codigo_ICAO__c` (GLO, AZU, TAM, LAP) |
| `Aeroporto__c` | Personalizado | 13 | `Codigo_ICAO__c` (SBCG, SBGR...) |
| `Voo__c` | Personalizado | 1.848 | `Chave_do_voo__c` |

O objeto `Voo__c` possui três relacionamentos de pesquisa (`Companhia__c` → Account, `Origem__c` e `Destino__c` → Aeroporto) e um campo de fórmula que calcula o atraso na partida em minutos. Os campos estão detalhados em [`docs/modelo_salesforce.md`](docs/modelo_salesforce.md).

## Etapas do projeto

1. **Preparação (`python/prepara_dados.py`):** filtra os voos de SBCG, corrige horários com fração de segundo, cria a chave única de cada voo, converte o fuso horário de Brasília para UTC, adiciona os aeroportos estrangeiros e interrompe a execução se encontrar erros (como chave duplicada, voo cancelado com horário real ou código desconhecido).
2. **Importação no Salesforce:** realizada pelo Assistente de importação de dados na seguinte ordem: companhias, aeroportos e voos. Com o código ICAO marcado como ID externo, o Salesforce faz as ligações automaticamente.
3. **Carga incremental (upsert):** setembro foi importado primeiro e outubro depois, usando a `Chave_do_voo__c`. Quando setembro precisou ser reimportado para corrigir o fuso horário, o upsert atualizou os 922 voos sem criar duplicatas.
4. **Extração para o Oracle (`python/extrai_salesforce.py`):** consulta os dados via SOQL, valida chaves, relacionamentos e a fórmula do atraso, e grava na tabela `VOOS`. Se alguma conferência falhar, nenhum dado é gravado.

## Resultados das conferências

| Conferência | Arquivo de origem | Salesforce | Oracle |
| --- | --- | --- | --- |
| Total de voos | 1.848 | 1.848 | 1.848 |
| Companhia × situação (7 combinações) | igual | igual | igual |
| Atraso calculado × fórmula do Salesforce | | 1.848 de 1.848 conferem | |
| Atraso médio por companhia | igual | | igual |

**Atraso na partida (voos realizados com horário previsto — set. e out./2026):**

| Companhia | Voos | Atraso médio | Mais de 15 min |
| --- | --- | --- | --- |
| Gol | 489 | 10,2 min | 21,7% |
| LATAM | 808 | 9,2 min | 25,1% |
| Azul | 505 | 6,0 min | 14,1% |

A Gol apresentou a maior média, mas a LATAM teve a maior proporção de voos com mais de 15 minutos de atraso. Isso sugere que poucos atrasos longos elevaram a média da Gol, enquanto a proporção mostra a frequência.

## Problemas encontrados

Seis problemas foram registrados em [`docs/problemas_encontrados.md`](docs/problemas_encontrados.md). Os principais foram:

- **Fuso horário:** o arquivo VRA não informa o fuso, e o Salesforce interpretou os horários como UTC, deixando-os 3 horas adiantados. O erro foi identificado em uma consulta SOQL e corrigido no script.
- **Aeroportos sobrescritos:** um erro de índice no pandas fez os aeroportos estrangeiros substituírem linhas existentes. A correção incluiu uma verificação entre entrada e saída.
- **Token ocultado pelo CLI:** versões recentes do Salesforce CLI não retornam mais o token no comando `sf org display`. O script passou a executar o SOQL diretamente pelo CLI.

## Como executar

```bash
pip install -r requirements.txt

# 1. Baixar em data/raw: VRA_202609.csv, VRA_202610.csv e AerodromosPublicos.csv
#    (sistemas.anac.gov.br/dadosabertos)
python python/prepara_dados.py

# 2. Criar os objetos no Salesforce (docs/modelo_salesforce.md) e importar
#    data/processed/companhias.csv, aeroportos.csv, voos_202609.csv e voos_202610.csv

# 3. No Oracle: executar sql/01_criar_usuario_voos.sql (SYSTEM) e sql/02_tabela_voos.sql (VOOS)

# 4. Autenticar e extrair os dados
sf org login web --alias voos
python python/extrai_salesforce.py
```

As consultas SQL estão em [`sql/03_analises.sql`](sql/03_analises.sql) e as consultas SOQL em [`docs/consultas_soql.md`](docs/consultas_soql.md).

## Próximos passos

- Implementar extração incremental, buscando apenas registros alterados desde a última execução (`WHERE LastModifiedDate > ...`).
- Carregar os dados de novembro mantendo apenas os dois meses mais recentes, devido ao limite de 5 MB.
- Versionar a estrutura do Salesforce como metadados usando `sf project retrieve start`.
