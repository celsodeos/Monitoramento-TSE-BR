#!/usr/bin/env python3
"""Recorta dos pacotes do SIG/TSE (já extraídos em dados/brutos) os processos originários de campanha
nos TREs de algumas UFs, com suas decisões e partes. Uso: python coleta/extrair_tres.py --ufs RJ SP --saida pasta"""
import argparse, glob, os, pandas as pd
CL = ["REPRESENTAÇÃO","REPRESENTAÇÃO ESPECIAL","DIREITO DE RESPOSTA","NOTÍCIA DE IRREGULARIDADE EM PROPAGANDA ELEITORAL",
      "AÇÃO DE INVESTIGAÇÃO JUDICIAL ELEITORAL","TUTELA CAUTELAR ANTECEDENTE"]
ap = argparse.ArgumentParser(); ap.add_argument("--ufs", nargs="+", required=True); ap.add_argument("--saida", required=True)
a = ap.parse_args(); os.makedirs(a.saida, exist_ok=True)
for ano in ("2018", "2022", "2026"):
    rd = lambda t: pd.read_csv(glob.glob(f"dados/brutos/{ano}/{t}/*.csv")[0], sep=";", encoding="latin1", dtype=str)
    P = rd("processo"); P = P[P.SG_UF_TRIBUNAL.isin(a.ufs) & (P.NR_INSTANCIA == "2") & P.DS_CLASSE.isin(CL)]
    nums = set(P.NR_PROCESSO)
    P.to_csv(f"{a.saida}/P{ano}.csv.gz", index=False)
    for t, k in (("decisoes", "D"), ("partes", "X")):
        d = rd(t); d = d[d.NR_PROCESSO.isin(nums)]; d.to_csv(f"{a.saida}/{k}{ano}.csv.gz", index=False)
    print(ano, len(P))
