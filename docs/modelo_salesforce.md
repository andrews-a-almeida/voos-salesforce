# Modelo no Salesforce

Os objetos e campos foram criados pela Configuração (Gerenciador de objetos). Para recriar o projeto, crie os campos com estes nomes de API.

## Account (companhia aérea)

Objeto padrão. Um campo novo:

| Rótulo | Nome de API | Tipo | Observação |
| --- | --- | --- | --- |
| Código ICAO | `Codigo_ICAO__c` | Texto(3) | Exclusivo e ID externo |

## Aeroporto__c

| Rótulo | Nome de API | Tipo | Observação |
| --- | --- | --- | --- |
| Nome de Aeroporto | `Name` | Texto(80) | Nome do registro |
| Código ICAO | `Codigo_ICAO__c` | Texto(4) | Obrigatório, exclusivo e ID externo |
| Cidade | `Cidade__c` | Texto(80) | |
| UF | `UF__c` | Texto(2) | Vazio para aeroportos estrangeiros |
| País | `Pais__c` | Texto(40) | |

## Voo__c

| Rótulo | Nome de API | Tipo | Observação |
| --- | --- | --- | --- |
| Nome de Voo | `Name` | Texto(80) | Companhia e número, como `GLO 1213` |
| Chave do voo | `Chave_do_voo__c` | Texto(40) | Obrigatório, exclusivo e ID externo. Companhia, número, origem e horário: `GLO-1213-SBCG-202609020650` |
| Companhia | `Companhia__c` | Pesquisa (Account) | Relacionamento filho: `Voos` |
| Origem | `Origem__c` | Pesquisa (Aeroporto) | Relacionamento filho: `Voos_Origem` |
| Destino | `Destino__c` | Pesquisa (Aeroporto) | Relacionamento filho: `Voos_Destino` |
| Número do voo | `numero_voo__c` | Texto(10) | |
| Código DI | `codigo_di__c` | Texto(2) | Tipo de autorização (0 = regular) |
| Tipo de linha | `Tipo_de_linha__c` | Texto(1) | Código da ANAC, como N (nacional) e I (internacional) |
| Situação | `Situacao__c` | Lista de opções | Conjunto global: Realizado, Cancelado |
| Partida prevista | `Partida_prevista__c` | Data/Hora | |
| Partida real | `Partida_real__c` | Data/Hora | |
| Chegada prevista | `Chegada_prevista__c` | Data/Hora | |
| Chegada real | `Chegada_real__c` | Data/Hora | |
| Atraso na partida (min) | `Atraso_na_partida__c` | Fórmula (Número, 0 casas) | `(Partida_Real__c - Partida_Prevista__c) * 24 * 60`, campos em branco tratados como em branco |

## Por que ID externo

Os arquivos trazem só as siglas (`GLO`, `SBCG`). Com o Código ICAO marcado como ID externo, o Assistente de importação acha a companhia e os aeroportos pela sigla e preenche as ligações sozinho. A Chave do voo, também ID externo, permite a carga como **upsert**: se o voo já existe, é atualizado; se não, é criado.

## Por que a fórmula multiplica por 24 e por 60

No Salesforce, a diferença entre dois campos Data/Hora sai em dias, com casas decimais. Multiplicar por 24 e por 60 transforma em minutos.
