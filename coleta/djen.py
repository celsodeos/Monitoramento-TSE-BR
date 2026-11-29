#!/usr/bin/env python3
"""Coleta no Diário de Justiça Eletrônico Nacional (API pública de comunicações do CNJ) o teor das
intimações dos processos de campanha no TSE, para identificar o resultado das decisões.

Uso: python coleta/djen.py --entrada dados/derivados/processos_campanhas.csv --anos 2026 --saida djen.jsonl.gz
"""
import argparse, csv, gzip, json, re, sys, time, urllib.parse, urllib.request, urllib.error

API = "https://comunicaapi.pje.jus.br/api/v1/comunicacao"

def consultar(params, tentativas=4):
    url = API + "?" + urllib.parse.urlencode(params)
    espera = 3
    for t in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "monitor-contencioso-eleitoral"})
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.load(r), None
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and t < tentativas - 1:
                time.sleep(espera); espera *= 2; continue
            return None, f"HTTP {e.code}"
        except Exception as e:
            if t < tentativas - 1:
                time.sleep(espera); espera *= 2; continue
            return None, str(e)[:200]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--entrada", required=True); ap.add_argument("--saida", required=True)
    ap.add_argument("--anos", nargs="+", default=["2026"]); ap.add_argument("--limite", type=int, default=0)
    ap.add_argument("--minutos", type=float, default=80); ap.add_argument("--pausa", type=float, default=0.7)
    a = ap.parse_args()
    nums = [r["numero_cnj"] for r in csv.DictReader(open(a.entrada, encoding="utf-8")) if r["eleicao"] in a.anos]
    if a.limite: nums = nums[:a.limite]
    t0 = time.time(); ok = vazio = erro = 0
    with gzip.open(a.saida, "wt", encoding="utf-8") as out:
        for i, n in enumerate(nums, 1):
            if (time.time() - t0) / 60 > a.minutos: print("tempo esgotado", flush=True); break
            itens, pagina, err = [], 1, None
            while True:
                d, err = consultar({"numeroProcesso": re.sub(r"\D", "", n), "pagina": pagina, "itensPorPagina": 100})
                if err or not d: break
                lote = d.get("items") or d.get("itens") or []
                itens += lote
                if len(lote) < 100: break
                pagina += 1
            out.write(json.dumps({"numero_cnj": n, "erro": err, "itens": itens}, ensure_ascii=False) + "\n")
            if err: erro += 1
            elif itens: ok += 1
            else: vazio += 1
            if i % 50 == 0: print(f"{i}/{len(nums)} | com itens {ok}, vazios {vazio}, erros {erro} | {(time.time()-t0)/60:.1f} min", flush=True)
            time.sleep(a.pausa)
    print(f"::notice title=DJEN::{ok} com itens, {vazio} vazios, {erro} erros de {len(nums)}")

if __name__ == "__main__":
    main()
