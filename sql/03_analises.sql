-- =====================================================================
-- 03_analises.sql
-- Análises sobre os voos extraídos do Salesforce.
-- Executar conectado como VOOS.
-- =====================================================================

-- Um voo conferido de perto: horários de volta em horário de Brasília
-- Esperado: 02/09/2026 06:50 e 06:40, atraso -10
SELECT nome, origem_icao, destino_icao,
       TO_CHAR(partida_prevista, 'DD/MM/YYYY HH24:MI') AS partida_prevista,
       TO_CHAR(partida_real,     'DD/MM/YYYY HH24:MI') AS partida_real,
       atraso_partida_min
FROM   voos
WHERE  chave_voo = 'GLO-1213-SBCG-202609020650';

-- Atraso médio e proporção de voos com mais de 15 minutos, por companhia
-- (o setor costuma contar como atrasado o voo com mais de 15 minutos)
SELECT companhia_icao,
       COUNT(*)                                            AS voos_realizados,
       ROUND(AVG(atraso_partida_min), 1)                   AS atraso_medio_min,
       ROUND(100 * AVG(CASE WHEN atraso_partida_min > 15
                            THEN 1 ELSE 0 END), 1)         AS pct_mais_15_min
FROM   voos
WHERE  situacao = 'Realizado'
AND    atraso_partida_min IS NOT NULL
GROUP  BY companhia_icao
ORDER  BY atraso_medio_min DESC;

-- Voos por mês, em horário de Brasília (pela partida prevista, ou pela real nos voos extras)
SELECT TO_CHAR(NVL(partida_prevista, partida_real), 'YYYY-MM') AS mes,
       COUNT(*)                                               AS voos,
       SUM(CASE WHEN situacao = 'Cancelado' THEN 1 ELSE 0 END) AS cancelados
FROM   voos
GROUP  BY TO_CHAR(NVL(partida_prevista, partida_real), 'YYYY-MM')
ORDER  BY mes;

-- Destinos mais frequentes a partir de Campo Grande
SELECT destino_icao, COUNT(*) AS voos
FROM   voos
WHERE  origem_icao = 'SBCG'
GROUP  BY destino_icao
ORDER  BY voos DESC;
