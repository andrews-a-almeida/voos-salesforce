-- =====================================================================
-- 01_criar_usuario_voos.sql
-- Cria o usuário (esquema) do projeto de voos, separado do PRF.
-- Executar conectado como SYSTEM no serviço FREEPDB1.
-- Troque a senha antes de executar. Nunca versione a senha real.
-- =====================================================================

CREATE USER voos IDENTIFIED BY "TROQUE_A_SENHA"
  DEFAULT TABLESPACE users
  QUOTA UNLIMITED ON users;

GRANT DB_DEVELOPER_ROLE TO voos;

-- Conferência
SELECT username, default_tablespace, account_status, created
FROM   dba_users
WHERE  username = 'VOOS';
