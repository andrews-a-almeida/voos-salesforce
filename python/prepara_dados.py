"""
Prepara os dados do VRA (ANAC) para carregar no Salesforce.

Le os arquivos de data/raw, faz o recorte de um aeroporto, limpa os dados,
confere a qualidade e grava os CSVs prontos em data/processed:

    companhias.csv     -> objeto Account
    aeroportos.csv     -> objeto Aeroporto__c
    voos_AAAAMM.csv    -> objeto Voo__c (um arquivo por mes)

Uso (na pasta voos-salesforce):
    python python/prepara_dados.py
"""

from pathlib import Path

import pandas as pd

AEROPORTO = "SBCG"  # Campo Grande
MESES = ["202609", "202610"]

RAIZ = Path(__file__).resolve().parent.parent
RAW = RAIZ / "data" / "raw"
SAIDA = RAIZ / "data" / "processed"

# A ANAC nao publica o nome da companhia no VRA, so a sigla ICAO.
COMPANHIAS = {
    "TAM": "LATAM Airlines Brasil",
    "AZU": "Azul Linhas Aéreas",
    "GLO": "Gol Linhas Aéreas",
    "LAP": "Paranair",
}

# Aeroportos estrangeiros nao estao no cadastro de aerodromos publicos da ANAC.
ESTRANGEIROS = {
    "SGAS": ("Aeroporto Internacional Silvio Pettirossi", "Assunção", "", "Paraguai"),
    "SPJC": ("Aeroporto Internacional Jorge Chávez", "Lima", "", "Peru"),
}

UF = {
    "Acre": "AC", "Alagoas": "AL", "Amapá": "AP", "Amazonas": "AM", "Bahia": "BA",
    "Ceará": "CE", "Distrito Federal": "DF", "Espírito Santo": "ES", "Goiás": "GO",
    "Maranhão": "MA", "Mato Grosso": "MT", "Mato Grosso do Sul": "MS",
    "Minas Gerais": "MG", "Pará": "PA", "Paraíba": "PB", "Paraná": "PR",
    "Pernambuco": "PE", "Piauí": "PI", "Rio de Janeiro": "RJ",
    "Rio Grande do Norte": "RN", "Rio Grande do Sul": "RS", "Rondônia": "RO",
    "Roraima": "RR", "Santa Catarina": "SC", "São Paulo": "SP", "Sergipe": "SE",
    "Tocantins": "TO",
}

COLUNAS_VRA = {
    "ICAO Empresa Aérea": "empresa",
    "Número Voo": "numero",
    "Código Autorização (DI)": "codigo_di",
    "Código Tipo Linha": "tipo_linha",
    "ICAO Aeródromo Origem": "origem",
    "ICAO Aeródromo Destino": "destino",
    "Partida Prevista": "partida_prevista",
    "Partida Real": "partida_real",
    "Chegada Prevista": "chegada_prevista",
    "Chegada Real": "chegada_real",
    "Situação Voo": "situacao",
}
HORARIOS = ["partida_prevista", "partida_real", "chegada_prevista", "chegada_real"]


class FalhaQualidade(Exception):
    pass


def ler_vra(mes):
    # A 1a linha do arquivo e "Atualizado em: ...", por isso skiprows=1.
    df = pd.read_csv(RAW / f"VRA_{mes}.csv", sep=";", skiprows=1,
                     encoding="utf-8-sig", dtype=str)
    faltando = set(COLUNAS_VRA) - set(df.columns)
    if faltando:
        raise FalhaQualidade(f"VRA_{mes}: colunas ausentes {faltando}")
    return df[list(COLUNAS_VRA)].rename(columns=COLUNAS_VRA)


def tratar_voos(df, mes):
    total = len(df)
    df = df[(df["origem"] == AEROPORTO) | (df["destino"] == AEROPORTO)].copy()
    print(f"VRA_{mes}: {total} voos no Brasil, {len(df)} em {AEROPORTO}")

    # Alguns horarios vem como "07:15:00.100000000": corta a fracao.
    for c in HORARIOS:
        frac = df[c].str.len().gt(19).sum()
        if frac:
            print(f"  aviso: {frac} horarios com fracao em {c}")
        df[c] = pd.to_datetime(df[c].str[:19], format="%Y-%m-%d %H:%M:%S")

    df["situacao"] = df["situacao"].str.capitalize()  # REALIZADO -> Realizado

    # Chave do voo: companhia + numero + origem + horario (previsto, ou real
    # nos voos extras, que nao tem horario previsto).
    base = df["partida_prevista"].fillna(df["partida_real"])
    df["chave"] = (df["empresa"] + "-" + df["numero"] + "-" + df["origem"]
                   + "-" + base.dt.strftime("%Y%m%d%H%M"))
    df["nome"] = df["empresa"] + " " + df["numero"]

    # Checagens: param o script se algo estiver errado.
    if df["chave"].isna().any():
        raise FalhaQualidade(f"VRA_{mes}: voo sem horario previsto nem real")
    dup = df["chave"].duplicated().sum()
    if dup:
        raise FalhaQualidade(f"VRA_{mes}: {dup} chaves de voo repetidas")
    cancelado_com_real = ((df["situacao"] == "Cancelado")
                          & df["partida_real"].notna()).sum()
    if cancelado_com_real:
        raise FalhaQualidade(f"VRA_{mes}: {cancelado_com_real} cancelados com partida real")
    realizado_sem_real = ((df["situacao"] == "Realizado")
                          & df["partida_real"].isna()).sum()
    if realizado_sem_real:
        raise FalhaQualidade(f"VRA_{mes}: {realizado_sem_real} realizados sem partida real")

    print(f"  realizados: {(df['situacao'] == 'Realizado').sum()} | "
          f"cancelados: {(df['situacao'] == 'Cancelado').sum()} | "
          f"sem horario previsto (voos extras): {df['partida_prevista'].isna().sum()}")
    return df


def montar_aeroportos(siglas):
    cad = pd.read_csv(RAW / "AerodromosPublicos.csv", sep=";", skiprows=1,
                      encoding="latin1", dtype=str)
    cad = cad[cad["Código OACI"].isin(siglas)]
    aero = pd.DataFrame({
        "Codigo_ICAO__c": cad["Código OACI"],
        "Name": cad["Nome"],
        "Cidade__c": cad["Município Servido"],
        "UF__c": cad["UF"].map(UF),
        "Pais__c": "Brasil",
    }).reset_index(drop=True)
    if aero["UF__c"].isna().any():
        raise FalhaQualidade("UF sem sigla no cadastro de aerodromos")

    for sigla in sorted(set(siglas) - set(aero["Codigo_ICAO__c"])):
        if sigla not in ESTRANGEIROS:
            raise FalhaQualidade(f"aeroporto {sigla} nao esta no cadastro nem na lista de estrangeiros")
        nome, cidade, uf, pais = ESTRANGEIROS[sigla]
        print(f"  aviso: {sigla} fora do cadastro da ANAC, incluido a mao ({cidade}, {pais})")
        aero.loc[len(aero)] = [sigla, nome, cidade, uf, pais]

    # Confere se todo aeroporto dos voos entrou na tabela, uma vez cada.
    if sorted(aero["Codigo_ICAO__c"]) != sorted(set(siglas)):
        raise FalhaQualidade("a tabela de aeroportos nao bate com as siglas dos voos")
    return aero.sort_values("Codigo_ICAO__c")


def formatar_voos(df):
    # Os horarios do VRA estao em horario de Brasilia. O Salesforce guarda
    # tudo em UTC e, sem fuso no texto, entende o horario como UTC. Por isso
    # convertemos para UTC e escrevemos com "Z" no fim (Z = UTC).
    saida = pd.DataFrame({
        "Chave_do_voo__c": df["chave"],
        "Name": df["nome"],
        "Companhia_ICAO": df["empresa"],
        "Origem_ICAO": df["origem"],
        "Destino_ICAO": df["destino"],
        "Numero_Voo__c": df["numero"],
        "Codigo_DI__c": df["codigo_di"],
        "Tipo_de_linha__c": df["tipo_linha"],
        "Situacao__c": df["situacao"],
    })
    for c, campo in zip(HORARIOS, ["Partida_Prevista__c", "Partida_Real__c",
                                   "Chegada_Prevista__c", "Chegada_Real__c"]):
        utc = df[c].dt.tz_localize("America/Sao_Paulo").dt.tz_convert("UTC")
        saida[campo] = utc.dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    return saida


def main():
    SAIDA.mkdir(parents=True, exist_ok=True)
    voos = {mes: tratar_voos(ler_vra(mes), mes) for mes in MESES}
    todos = pd.concat(voos.values())

    dup = todos["chave"].duplicated().sum()
    if dup:
        raise FalhaQualidade(f"{dup} voos aparecem em mais de um mes")

    siglas_emp = set(todos["empresa"])
    sem_nome = siglas_emp - set(COMPANHIAS)
    if sem_nome:
        raise FalhaQualidade(f"companhias sem nome no dicionario: {sem_nome}")
    companhias = pd.DataFrame(
        [(s, COMPANHIAS[s]) for s in sorted(siglas_emp)],
        columns=["Codigo_ICAO__c", "Name"])

    aeroportos = montar_aeroportos(set(todos["origem"]) | set(todos["destino"]))

    companhias.to_csv(SAIDA / "companhias.csv", index=False, encoding="utf-8")
    aeroportos.to_csv(SAIDA / "aeroportos.csv", index=False, encoding="utf-8")
    for mes, df in voos.items():
        formatar_voos(df).to_csv(SAIDA / f"voos_{mes}.csv", index=False, encoding="utf-8")

    print(f"\nOK: {len(companhias)} companhias, {len(aeroportos)} aeroportos, "
          f"{len(todos)} voos. Arquivos em {SAIDA}")


if __name__ == "__main__":
    try:
        main()
    except FalhaQualidade as erro:
        raise SystemExit(f"FALHA DE QUALIDADE: {erro}")
