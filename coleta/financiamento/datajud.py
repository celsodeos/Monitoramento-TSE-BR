#!/usr/bin/env python3
"""Dimensão jurisdicional no DataJud (API Pública do CNJ): TSE e os 27 TREs.

Para cada tribunal e cada recorte (assunto ou classe ligados a financiamento), conta os
processos por ano de ajuizamento e por grau, e registra a data da atualização mais recente
da base (para mostrar quão atual é o dado).

Saídas: dados/financiamento/datajud_financiamento.csv, datajud_atualizacao.csv,
datajud_assuntos_tse.csv (assuntos mais frequentes no TSE, para conferir os nomes da TPU).
"""
import csv, json, os
from comum import SAIDA, get_json, log

CHAVE = os.environ.get("DATAJUD_API_KEY") or "cDZHYzlZa0JadVREZDJCendQbXY6SkJlTzNjLV9TRENyQk1RdnFKZGRQdw=="  # pública (CNJ)
URL = "https://api-publica.datajud.cnj.jus.br/{ep}/_search"
UFS = "ac al am ap ba ce df es go ma mg ms mt pa pb pe pi pr rj rn ro rr rs sc se sp to".split()
ENDPOINTS = ["api_publica_tse"] + [f"api_publica_tre-{u}" for u in UFS]
ASSUNTOS = {
    "captacao_gasto_ilicito_30A": "Captação ou Gasto Ilícito de Recursos Financeiros de Campanha Eleitoral",
    "abuso_poder_economico": "Abuso de Poder Econômico",
    "doacao_acima_limite": "Doação de Recursos Acima do Limite Legal",
    "fonte_vedada": "Fonte Vedada",
    "origem_nao_identificada": "Recursos de Origem não Identificada",
    "fefc": "Fundo Especial de Financiamento de Campanha",
    "fundo_partidario": "Fundo Partidário",
    "prestacao_contas_candidato": "Prestação de Contas - De Candidato",
    "prestacao_contas_partido": "Prestação de Contas - De Partido Político",
    "falsidade_ideologica": "Falsidade Ideológica",
}
CLASSES = {"classe_prestacao_contas_eleitorais": "Prestação de Contas Eleitorais",
           "classe_prestacao_contas_anual": "Prestação de Contas Anual"}


def consulta(ep, corpo):
    return get_json(URL.format(ep=ep), dados=json.dumps(corpo).encode(),
                    cabecalhos={"Authorization": f"APIKey {CHAVE}", "Content-Type": "application/json"}, timeout=90)


def aggs():
    return {"ano": {"date_histogram": {"field": "dataAjuizamento", "calendar_interval": "year", "format": "yyyy"}},
            "grau": {"terms": {"field": "grau", "size": 10}}}


def main():
    linhas, atual = [], []
    for ep in ENDPOINTS:
        try:
            r = consulta(ep, {"size": 0, "track_total_hits": True,
                              "aggs": {"ult": {"max": {"field": "dataHoraUltimaAtualizacao"}}}})
            atual.append({"endpoint": ep, "processos_na_base": r["hits"]["total"]["value"],
                          "ultima_atualizacao": r["aggregations"]["ult"].get("value_as_string")})
        except Exception as e:
            log("datajud", endpoint=ep, erro=str(e)[:300]); continue
        recortes = [(k, {"match_phrase": {"assuntos.nome": v}}) for k, v in ASSUNTOS.items()] + \
                   [(k, {"match_phrase": {"classe.nome": v}}) for k, v in CLASSES.items()]
        for k, q in recortes:
            try:
                r = consulta(ep, {"size": 0, "track_total_hits": True, "query": q, "aggs": aggs()})
            except Exception as e:
                log("datajud", endpoint=ep, recorte=k, erro=str(e)[:300]); continue
            tot = r["hits"]["total"]["value"]
            graus = {b["key"]: b["doc_count"] for b in r["aggregations"]["grau"]["buckets"]}
            for b in r["aggregations"]["ano"]["buckets"]:
                if b["doc_count"]:
                    linhas.append({"endpoint": ep, "recorte": k, "ano_ajuizamento": b["key_as_string"],
                                   "processos": b["doc_count"], "total_recorte": tot, "graus": json.dumps(graus)})
            if tot == 0:
                linhas.append({"endpoint": ep, "recorte": k, "ano_ajuizamento": "", "processos": 0, "total_recorte": 0, "graus": "{}"})
    with open(os.path.join(SAIDA, "datajud_financiamento.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["endpoint", "recorte", "ano_ajuizamento", "processos", "total_recorte", "graus"])
        w.writeheader(); w.writerows(linhas)
    with open(os.path.join(SAIDA, "datajud_atualizacao.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["endpoint", "processos_na_base", "ultima_atualizacao"]); w.writeheader(); w.writerows(atual)
    # nomes reais da TPU presentes no TSE (confere o filtro por nome)
    try:
        r = consulta("api_publica_tse", {"size": 200, "_source": ["assuntos", "classe"],
                                         "query": {"bool": {"should": [{"match": {"assuntos.nome": t}} for t in
                                                   ["recursos", "contas", "doação", "abuso", "captação", "fundo"]]}}})
        cont = {}
        for h in r["hits"]["hits"]:
            for a in h["_source"].get("assuntos", []) or []:
                if isinstance(a, dict):
                    chave = (a.get("codigo"), a.get("nome")); cont[chave] = cont.get(chave, 0) + 1
        with open(os.path.join(SAIDA, "datajud_assuntos_tse.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(["codigo", "nome", "ocorrencias_na_amostra"])
            for (cod, nome), n in sorted(cont.items(), key=lambda x: -x[1]):
                w.writerow([cod, nome, n])
    except Exception as e:
        log("datajud", amostra_assuntos_erro=str(e)[:300])
    log("datajud", linhas=len(linhas), tribunais=len(atual))


if __name__ == "__main__":
    main()
