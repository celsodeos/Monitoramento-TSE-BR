#!/usr/bin/env python3
"""Inventário do Portal de Dados Abertos do TSE (CKAN) para financiamento de campanha.

Grava dados/financiamento/inventario_portal.csv com todos os recursos encontrados
(pacote, arquivo, URL, data de modificação, tamanho) e escolhe, por eleição, o pacote
de prestação de contas de candidatos e o pacote processual a usar nas etapas seguintes
(dados/financiamento/escolhas.json).
"""
import csv, json, os, re, urllib.parse
from comum import SAIDA, get_json, existe, log

API = "https://dadosabertos.tse.jus.br/api/3/action/package_search?rows=1000&q="
BUSCAS = ["prestacao de contas", "prestação de contas eleitorais", "processual", "receitas", "despesas",
          "doadores", "fundo especial", "fundo partidario", "julgamento", "contas"]
ANOS = [2014, 2016, 2018, 2020, 2022, 2024, 2026]
CDN_PC = "https://cdn.tse.jus.br/estatistica/sead/odsele/prestacao_contas/"
CDN_PROC = "https://cdn.tse.jus.br/estatistica/sead/odsele/processual/"
PALPITES_PC = {  # usados só se o CKAN não devolver o recurso
    2014: ["prestacao_final_2014.zip", "prestacao_contas_final_2014.zip", "prestacao_de_contas_eleitorais_candidatos_2014.zip"],
    2016: ["prestacao_contas_final_2016.zip", "prestacao_de_contas_eleitorais_candidatos_2016.zip"],
}


def main():
    vistos, linhas = set(), []
    for q in BUSCAS:
        try:
            r = get_json(API + urllib.parse.quote(q))
        except Exception as e:
            log("descobrir", busca=q, erro=str(e)); continue
        for p in r.get("result", {}).get("results", []):
            for res in p.get("resources", []):
                url = res.get("url") or ""
                if url in vistos:
                    continue
                vistos.add(url)
                linhas.append({"pacote": p.get("name"), "titulo_pacote": p.get("title"), "recurso": res.get("name"),
                               "formato": res.get("format"), "url": url, "modificado": res.get("last_modified") or res.get("metadata_modified"),
                               "criado": res.get("created"), "tamanho": res.get("size")})
    linhas.sort(key=lambda x: (x["pacote"] or "", x["url"]))
    with open(os.path.join(SAIDA, "inventario_portal.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]) if linhas else ["url"]); w.writeheader(); w.writerows(linhas)
    log("descobrir", recursos=len(linhas))

    escolhas = {"prestacao_contas": {}, "processual": {}}
    urls = [l["url"] for l in linhas]
    for ano in ANOS:
        # prestação de contas de candidatos
        cand = [u for u in urls if str(ano) in u and re.search(r"prestacao", u) and u.endswith(".zip")
                and re.search(r"candidato|final", u) and not re.search(r"anual|partido|orgao|comite|parcial|_sup_|suplementar|cnpj|extrato", u)]
        cand.sort(key=lambda u: 0 if re.search(r"prestacao_final_|candidatos_", u) else 1)
        cand += [CDN_PC + n for n in PALPITES_PC.get(ano, [])] + [CDN_PC + f"prestacao_de_contas_eleitorais_candidatos_{ano}.zip"]
        for u in cand:
            info = existe(u)
            if info.get("ok"):
                escolhas["prestacao_contas"][ano] = {"url": u, **info}; break
        else:
            log("descobrir", ano=ano, prestacao_contas="não encontrado", tentativas=cand[:8])
        # pacote processual (SIG)
        u = CDN_PROC + f"processo_eleitoral_{ano}.zip"
        info = existe(u)
        if info.get("ok"):
            escolhas["processual"][ano] = {"url": u, "decisoes": CDN_PROC + f"processos_eleitorais_decisoes_{ano}.zip", **info}
    with open(os.path.join(SAIDA, "escolhas.json"), "w", encoding="utf-8") as f:
        json.dump(escolhas, f, ensure_ascii=False, indent=1)
    log("descobrir", escolhas=escolhas)


if __name__ == "__main__":
    main()
