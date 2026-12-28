-- =====================================================================
-- 02_tabela_voos.sql
-- Tabela que recebe os voos extraídos do Salesforce.
-- Executar conectado como VOOS.
-- =====================================================================

CREATE TABLE voos (
    id_salesforce       VARCHAR2(18)  CONSTRAINT pk_voos PRIMARY KEY,  -- Id do registro no Salesforce
    chave_voo           VARCHAR2(40)  NOT NULL CONSTRAINT uk_voos_chave UNIQUE,
    nome                VARCHAR2(80),
    companhia_icao      VARCHAR2(3),
    origem_icao         VARCHAR2(4),
    destino_icao        VARCHAR2(4),
    numero_voo          VARCHAR2(10),
    codigo_di           VARCHAR2(2),
    tipo_linha          VARCHAR2(1),
    situacao            VARCHAR2(20)
                        CONSTRAINT ck_voos_situacao CHECK (situacao IN ('Realizado', 'Cancelado')),
    -- Horários em horário de Brasília (o Salesforce entrega em UTC; o script converte)
    partida_prevista    DATE,
    partida_real        DATE,
    chegada_prevista    DATE,
    chegada_real        DATE,
    atraso_partida_min  NUMBER,        -- campo de fórmula do Salesforce
    sf_modificado_em    TIMESTAMP,     -- LastModifiedDate, em UTC
    dt_extracao         DATE DEFAULT SYSDATE NOT NULL
);

COMMENT ON TABLE voos IS 'Voos de Campo Grande (SBCG) extraídos do Salesforce (objeto Voo__c)';

-- Conferência
SELECT column_name, data_type, nullable
FROM   user_tab_columns
WHERE  table_name = 'VOOS'
ORDER  BY column_id;
