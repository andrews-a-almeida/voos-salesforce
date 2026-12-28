"""
Extrai os voos do Salesforce por SOQL, grava no Oracle e confere os números.

Passos (cada um só roda se o anterior deu certo):
  1. Confere o login do Salesforce CLI (sem senha nem token no código)
  2. Busca todos os voos com uma consulta SOQL
  3. Confere os dados recebidos (chave repetida, situação, atraso)
  4. Grava na tabela VOOS do Oracle (substitui o conteúdo, numa transação só)
  5. Reconciliação: Salesforce x Oracle, no total e por companhia e situação
Se a reconciliação falhar, nada é gravado (rollback).

Antes de rodar:
  sf org login web --alias voos        (uma vez, faz o login no navegador)

Uso (na pasta voos-salesforce):
  python python/extrai_salesforce.py
"""

import getpass
import json
import shutil
import subprocess
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import oracledb

ALIAS_SF = "voos"
USUARIO_ORACLE = "voos"
DSN = "localhost:1521/FREEPDB1"
BRASILIA = ZoneInfo("America/Sao_Paulo")

SOQL_VOOS = """
SELECT Id, Chave_do_voo__c, Name,
       Companhia__r.Codigo_ICAO__c, Origem__r.Codigo_ICAO__c, Destino__r.Codigo_ICAO__c,
       Numero_Voo__c, Codigo_DI__c, Tipo_de_linha__c, Situacao__c,
       Partida_prevista__c, Partida_real__c, Chegada_prevista__c, Chegada_real__c,
       Atraso_na_partida__c, LastModifiedDate
FROM   Voo__c
"""

SOQL_RESUMO = """
SELECT Companhia__r.Codigo_ICAO__c companhia, Situacao__c situacao, COUNT(Id) total
FROM   Voo__c
GROUP  BY Companhia__r.Codigo_ICAO__c, Situacao__c
"""

SQL_RESUMO = """
SELECT companhia_icao, situacao, COUNT(*)
FROM   voos
GROUP  BY companhia_icao, situacao
"""

SQL_INSERT = """
INSERT INTO voos (id_salesforce, chave_voo, nome, companhia_icao, origem_icao, destino_icao,
                  numero_voo, codigo_di, tipo_linha, situacao,
                  partida_prevista, partida_real, chegada_prevista, chegada_real,
                  atraso_partida_min, sf_modificado_em)
VALUES (:1, :2, :3, :4, :5, :6, :7, :8, :9, :10, :11, :12, :13, :14, :15, :16)
"""


class FalhaExtracao(Exception):
    pass


# ---------------------------------------------------------------------
# Passo 1: conexão com o Salesforce
# ---------------------------------------------------------------------
# O Salesforce CLI guarda o login feito no navegador e executa as consultas
# por nós. Assim o script não lida com senha nem com token de acesso.
SF = shutil.which("sf")


def rodar_sf(*argumentos):
    if SF is None:
        raise FalhaExtracao("Salesforce CLI não encontrado. Instale e abra um terminal novo.")
    resultado = subprocess.run([SF, *argumentos, "--target-org", ALIAS_SF, "--json"],
                               capture_output=True, text=True, encoding="utf-8")
    try:
        resposta = json.loads(resultado.stdout)
    except json.JSONDecodeError:
        raise FalhaExtracao(f"Resposta inesperada do Salesforce CLI:\n{resultado.stderr or resultado.stdout}")
    if resposta.get("status") != 0:
        raise FalhaExtracao(f"Salesforce CLI: {resposta.get('message')}")
    return resposta["result"]


def soql(consulta):
    """Roda uma consulta SOQL e devolve (registros, totalSize)."""
    resultado = rodar_sf("data", "query", "--query", " ".join(consulta.split()))
    return resultado["records"], resultado["totalSize"]


def conectar_salesforce():
    org = rodar_sf("org", "display")
    if org.get("connectedStatus") != "Connected":
        raise FalhaExtracao(f"Login do Salesforce CLI inválido. Rode: sf org login web --alias {ALIAS_SF}")
    print("  Conectado em", org["instanceUrl"], "como", org["username"])


# ---------------------------------------------------------------------
# Passo 2: extração
# ---------------------------------------------------------------------
def para_brasilia(texto):
    # O Salesforce devolve "2026-09-02T09:50:00.000+0000" (UTC).
    if texto is None:
        return None
    utc = datetime.strptime(texto, "%Y-%m-%dT%H:%M:%S.%f%z")
    return utc.astimezone(BRASILIA).replace(tzinfo=None)


def para_utc(texto):
    utc = datetime.strptime(texto, "%Y-%m-%dT%H:%M:%S.%f%z")
    return utc.astimezone(timezone.utc).replace(tzinfo=None)


def minusculas(registro):
    # O Salesforce devolve os nomes com a grafia real do campo (por exemplo,
    # numero_voo__c), que pode ser diferente da usada na consulta. Passando
    # tudo para minúsculas, a grafia deixa de importar.
    if isinstance(registro, dict):
        return {chave.lower(): minusculas(valor) for chave, valor in registro.items()}
    return registro


def icao(registro, relacao):
    # A relação vem como um dicionário, ou None se o campo estiver vazio.
    pai = registro[relacao]
    return pai["codigo_icao__c"] if pai else None


def extrair():
    # O CLI busca todas as páginas (o Salesforce entrega de 2.000 em 2.000).
    registros, _ = soql(SOQL_VOOS)
    _, total_sf = soql("SELECT COUNT() FROM Voo__c")
    print(f"  Recebidos: {len(registros)} voos | COUNT() no Salesforce: {total_sf}")
    if len(registros) != total_sf:
        raise FalhaExtracao("A extração não trouxe todos os voos do Salesforce")

    linhas = []
    for r in map(minusculas, registros):
        linhas.append((
            r["id"], r["chave_do_voo__c"], r["name"],
            icao(r, "companhia__r"), icao(r, "origem__r"), icao(r, "destino__r"),
            r["numero_voo__c"], r["codigo_di__c"], r["tipo_de_linha__c"], r["situacao__c"],
            para_brasilia(r["partida_prevista__c"]), para_brasilia(r["partida_real__c"]),
            para_brasilia(r["chegada_prevista__c"]), para_brasilia(r["chegada_real__c"]),
            r["atraso_na_partida__c"], para_utc(r["lastmodifieddate"]),
        ))
    return linhas


# ---------------------------------------------------------------------
# Passo 3: checagens nos dados recebidos
# ---------------------------------------------------------------------
def checar(linhas):
    chaves = [l[1] for l in linhas]
    if len(chaves) != len(set(chaves)):
        raise FalhaExtracao("Há chaves de voo repetidas no Salesforce")

    sem_ligacao = [l[1] for l in linhas if None in (l[3], l[4], l[5])]
    if sem_ligacao:
        raise FalhaExtracao(f"{len(sem_ligacao)} voos sem companhia, origem ou destino. Ex.: {sem_ligacao[:3]}")

    # Confere a fórmula do Salesforce: o atraso deve ser partida real - prevista.
    divergentes = 0
    for l in linhas:
        prevista, real, atraso = l[10], l[11], l[14]
        if prevista and real:
            calculado = round((real - prevista).total_seconds() / 60)
            if atraso is None or round(atraso) != calculado:
                divergentes += 1
        elif atraso is not None:
            divergentes += 1
    if divergentes:
        raise FalhaExtracao(f"{divergentes} voos com atraso diferente do calculado")
    print("  Checagens OK: chaves únicas, ligações preenchidas, atraso confere com a fórmula")


# ---------------------------------------------------------------------
# Passos 4 e 5: gravação e reconciliação
# ---------------------------------------------------------------------
def gravar_e_reconciliar(conexao, linhas):
    with conexao.cursor() as cursor:
        cursor.execute("DELETE FROM voos")
        cursor.executemany(SQL_INSERT, linhas)

        cursor.execute("SELECT COUNT(*) FROM voos")
        total_oracle = cursor.fetchone()[0]

        resumo_sf = {(r["companhia"], r["situacao"]): r["total"]
                     for r in map(minusculas, soql(SOQL_RESUMO)[0])}
        cursor.execute(SQL_RESUMO)
        resumo_oracle = {(c, s): t for c, s, t in cursor.fetchall()}

    print(f"\n  {'Companhia':<10}{'Situação':<12}{'Salesforce':>11}{'Oracle':>8}")
    for chave in sorted(resumo_sf.keys() | resumo_oracle.keys()):
        print(f"  {chave[0]:<10}{chave[1]:<12}{resumo_sf.get(chave, 0):>11}{resumo_oracle.get(chave, 0):>8}")
    print(f"  {'Total':<22}{len(linhas):>11}{total_oracle:>8}\n")

    if total_oracle != len(linhas) or resumo_sf != resumo_oracle:
        conexao.rollback()
        raise FalhaExtracao("Reconciliação falhou: Salesforce e Oracle não batem. Nada foi gravado.")
    conexao.commit()
    print("  Reconciliação OK. Dados gravados no Oracle.")


def main():
    print("1. Conectando no Salesforce")
    conectar_salesforce()
    print("2. Extraindo os voos por SOQL")
    linhas = extrair()
    print("3. Conferindo os dados")
    checar(linhas)
    print("4. Gravando no Oracle e reconciliando")
    senha = getpass.getpass("  Senha do usuário VOOS no Oracle: ")
    with oracledb.connect(user=USUARIO_ORACLE, password=senha, dsn=DSN) as conexao:
        gravar_e_reconciliar(conexao, linhas)


if __name__ == "__main__":
    try:
        main()
    except FalhaExtracao as erro:
        raise SystemExit(f"\nFALHA: {erro}")
