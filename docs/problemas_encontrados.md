# Problemas encontrados

Cada problema tem o que aconteceu, como foi descoberto, a causa e a correção.

## 1. Horários com fração de segundo

- **O que aconteceu:** 5.818 voos de outubro tinham horário como `07:15:00.100000000`, e o resto como `07:15:00`.
- **Como foi descoberto:** no perfil inicial dos dados, contando o tamanho dos textos de horário.
- **Correção:** o script corta o horário nos 19 primeiros caracteres antes de converter, e avisa quantos tinham fração.

## 2. Aeroportos estrangeiros sobrescrevendo linhas

- **O que aconteceu:** a primeira importação de aeroportos teve 11 registros, mas deveriam ser 13. Faltavam Vitória (SBVT) e Assunção (SGAS).
- **Como foi descoberto:** conferindo o arquivo gerado depois da importação.
- **Causa:** a tabela de aeroportos herdou os índices das linhas do cadastro da ANAC, que não são 0, 1, 2... Ao acrescentar os estrangeiros com `aero.loc[len(aero)]`, o script usou um índice que já existia e gravou por cima de outra linha.
- **Correção:** `reset_index(drop=True)` antes de acrescentar, e uma checagem nova: a lista de aeroportos precisa ter exatamente as siglas que aparecem nos voos.
- **Lição:** nenhuma checagem pegou o erro porque nenhuma comparava a saída com a entrada. Toda transformação precisa de uma reconciliação.

## 3. UF obrigatória e aeroporto sem UF

- **O que aconteceu:** 1 aeroporto falhou na importação com `REQUIRED_FIELD_MISSING: [UF__c]`.
- **Causa:** o campo UF foi criado como obrigatório, e Lima (SPJC) não tem UF.
- **Correção:** o campo passou a ser opcional. A segunda importação, como upsert pelo Código ICAO, atualizou os 10 que já existiam e criou os 3 que faltavam.

## 4. Fuso horário

- **O que aconteceu:** o voo GLO 1213, previsto para 06:50, ficou gravado como `06:50 UTC`, ou seja, 03:50 em Brasília.
- **Como foi descoberto:** conferindo um voo por SOQL depois da primeira carga.
- **Causa:** o VRA não informa o fuso dos horários. Sem fuso no texto, o Salesforce entende o horário como UTC.
- **Como o fuso foi confirmado:** pela distribuição dos voos por hora. O movimento é baixo entre 0h e 4h e tem picos às 8h e às 17h, o padrão de um dia em horário de Brasília. O voo também confirma: 1h45 de Campo Grande a Congonhas.
- **Correção:** o script converte de `America/Sao_Paulo` para UTC e escreve o horário com `Z` no fim. Setembro foi recarregado por upsert, sem duplicar. Na extração, o script converte de volta para Brasília.
- **O que não mudou:** o atraso já estava certo, porque os dois horários tinham o mesmo deslocamento.
- **Efeito colateral útil:** `CALENDAR_MONTH()` no SOQL conta pelo mês em UTC. Um voo da noite de 31/10 em Brasília aparece em novembro. Com `convertTimezone()`, a contagem usa o fuso do usuário.

## 5. Token mascarado pelo Salesforce CLI

- **O que aconteceu:** a primeira versão da extração recebeu `INVALID_AUTH_HEADER`.
- **Como foi descoberto:** medindo o token sem mostrá-lo: 54 caracteres, começando com `[RE` (de `[REDACTED]`) e sem o `!` que todo token tem.
- **Causa:** as versões novas do Salesforce CLI não entregam mais o token de acesso no `sf org display`.
- **Correção:** o script passou a executar o SOQL pelo próprio CLI (`sf data query --json`). Ele não lida mais com token nenhum.

## 6. Nomes de API com grafia diferente

- **O que aconteceu:** alguns campos foram criados com nomes como `numero_voo__c` e `Chave_do_voo__c`, diferentes do planejado (`Numero_Voo__c`, `Chave_Voo__c`).
- **Efeito no Salesforce:** nenhum para os de mesma grafia, porque o Salesforce não diferencia maiúsculas de minúsculas nos nomes de API.
- **Efeito no Python:** a resposta da API traz a grafia real do campo, e o dicionário do Python diferencia maiúsculas de minúsculas (`KeyError: 'Numero_Voo__c'`).
- **Correção:** o CSV passou a usar os nomes criados (`Chave_do_voo__c`, `Tipo_de_linha__c`), e a extração passa todos os nomes da resposta para minúsculas antes de ler.

## Outros pontos de qualidade da fonte

- Voos cancelados não têm horário real, e voos extras não têm horário previsto: nos dois casos, o atraso fica vazio.
- O cadastro de aeródromos traz a UF por extenso ("Mato Grosso do Sul"), e o script converte para a sigla.
- O nome do Galeão vem todo em maiúsculas no cadastro, diferente dos outros.
- Os aeroportos estrangeiros (Assunção e Lima) não estão no cadastro de aeródromos públicos, que é só do Brasil. Foram incluídos à mão, com aviso.
