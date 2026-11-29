#!/usr/bin/env python3
"""Resume, por processo, os andamentos do DataJud dos processos de campanha no TSE.

Lê dados/brutos/datajud/tse.jsonl.gz (gerado por datajud_lote.py) e grava um CSV com:
liminar (apreciada, concedida, primeira decisão e data), resultado de mérito e a primeira
decisão de qualquer tipo (liminar ou mérito), usada para medir se o pedido foi atendido.
Uso: python coleta/datajud_resumo_tse.py --entrada ... --saida ...
"""
import argparse, csv, gzip, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from datajud_tres import LIMINAR, RESULTADO  # noqa: E402

ATENDE = {339: "atendido", 892: "atendido em parte", 792: "negado", 219: "atendido", 221: "atendido em parte",
          220: "negado", 12325: "perda do objeto", 235: "não conhecido", 236: "negado seguimento", 901: "negado seguimento"}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--entrada", required=True); ap.add_argument("--saida", required=True)
    a = ap.parse_args()
    linhas = []
    with gzip.open(a.entrada, "rt", encoding="utf-8") as f:
        for l in f:
            r = json.loads(l)
            hits = r.get("hits") or r.get("resultado") or []
            num = r.get("numero_cnj") or r.get("numero")
            srcs = [h.get("_source", h) for h in hits]
            srcs = [s for s in srcs if s.get("grau") in ("SUP", "G2", None)] or srcs
            if not srcs:
                linhas.append({"numero_cnj": num, "encontrado": "não"}); continue
            ms = sorted(srcs[0].get("movimentos") or [], key=lambda m: m.get("dataHora") or "")
            lim = [m for m in ms if m.get("codigo") in LIMINAR]
            res = [m for m in ms if m.get("codigo") in RESULTADO]
            dec = [m for m in ms if m.get("codigo") in ATENDE]
            linhas.append({"numero_cnj": num, "encontrado": "sim", "n_movimentos": len(ms),
                "lim_dec": "sim" if lim else "não", "lim_conc": "sim" if any(m["codigo"] in (339, 892) for m in lim) else "não",
                "lim_1a": LIMINAR[lim[0]["codigo"]] if lim else "", "lim_data": lim[0].get("dataHora", "") if lim else "",
                "resultado_1o": RESULTADO[res[0]["codigo"]] if res else "", "resultado_data": res[0].get("dataHora", "") if res else "",
                "dec1": ATENDE[dec[0]["codigo"]] if dec else "", "dec1_codigo": dec[0]["codigo"] if dec else "",
                "dec1_data": dec[0].get("dataHora", "") if dec else "",
                "codigos": " ".join(f'{m.get("codigo")}@{(m.get("dataHora") or "")[:10]}' for m in ms if m.get("codigo") in ATENDE or m.get("codigo") in RESULTADO)})
    campos = ["numero_cnj", "encontrado", "n_movimentos", "lim_dec", "lim_conc", "lim_1a", "lim_data", "resultado_1o",
              "resultado_data", "dec1", "dec1_codigo", "dec1_data", "codigos"]
    with open(a.saida, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos); w.writeheader(); w.writerows(linhas)
    print(len(linhas), "processos;", sum(1 for x in linhas if x.get("encontrado") == "sim"), "encontrados")

if __name__ == "__main__":
    main()
