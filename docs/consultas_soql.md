# Consultas SOQL

Executadas no Console da Web do Salesforce (Query data). Consultas com `COUNT` ou `GROUP BY` não são editáveis pelo construtor, mas rodam com **Run Query**.

## Diferenças do SQL que apareceram no projeto

- Não existe `SELECT *`: os campos são listados um a um.
- Não existe `JOIN`: as ligações são seguidas com `__r`, como `Companhia__r.Name`.
- Conta-se pelo `Id`: `COUNT(Id)`. O `COUNT()` sem nada devolve só o total de registros.
- Sem `ORDER BY`, a ordem do resultado não é garantida.
- Datas e horas são guardadas em UTC. Funções como `CALENDAR_MONTH()` usam UTC, a menos que se use `convertTimezone()`.

## Conferência da carga

```sql
-- Total de voos (esperado: 1.848)
SELECT COUNT(Id) total FROM Voo__c

-- Voos por companhia e situação, seguindo a ligação com a Account
SELECT Companhia__r.Name, Situacao__c, COUNT(Id) total
FROM   Voo__c
GROUP  BY Companhia__r.Name, Situacao__c
ORDER  BY Companhia__r.Name

-- Aeroportos por país (esperado: Brasil 11, Paraguai 1, Peru 1)
SELECT Pais__c, COUNT(Id) total
FROM   Aeroporto__c
GROUP  BY Pais__c
```

## Um voo conferido de perto

```sql
SELECT Name, Origem__r.Name, Destino__r.Cidade__c,
       Partida_prevista__c, Partida_real__c, Atraso_na_partida__c
FROM   Voo__c
WHERE  Chave_do_voo__c = 'GLO-1213-SBCG-202609020650'
```

Resultado: partida prevista `2026-09-02T09:50:00.000+0000` (06:50 em Brasília) e atraso −10.

## Voos por mês: UTC × horário de Brasília

```sql
-- Em UTC: 900 (set.), 924 (out.) e 1 (nov.)
SELECT CALENDAR_MONTH(Partida_real__c) mes, COUNT(Id) total
FROM   Voo__c
WHERE  Situacao__c = 'Realizado'
GROUP  BY CALENDAR_MONTH(Partida_real__c)

-- No fuso do usuário (Brasília): 903 e 922
SELECT CALENDAR_MONTH(convertTimezone(Partida_real__c)) mes, COUNT(Id) total
FROM   Voo__c
WHERE  Situacao__c = 'Realizado'
GROUP  BY CALENDAR_MONTH(convertTimezone(Partida_real__c))
```
