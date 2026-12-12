#!/usr/bin/env python3
"""Dimensão jurisdicional no SIG/TSE (pacotes "processual" do Portal de Dados Abertos).

Para cada eleição com pacote disponível:
  proc_classes.csv        – todas as classes, com contagem (auditoria do filtro)
  proc_assuntos.csv       – todos os assuntos principais, com contagem
  proc_financiamento.csv  – processos ligados a financiamento: eleição × instância × classe × assunto × UF
  proc_fin_decisoes.csv   – tipos de decisão nesses processos (todas as colunas DS_* do pacote de decisões)
  proc_colunas.json       – cabeçalhos lidos (auditoria)

O filtro é amplo de propósito (classe ou assunto principal): prestação de contas,
captação/gasto ilícito (art. 30-A), abuso de poder econômico, doação acima do limite,
fonte vedada, origem não identificada, fundos públicos e falsidade ideológica eleitoral.
"""
import glob, io, json, os, re, zipfile
import pandas as pd
from comum import SAIDA, TMP, baixar_arquivo, log, norm

FIN = re.compile(r"prestacao_de_contas|presta_contas|contas_eleitora|captacao_ou_gasto|gasto_ilicito|arrecadacao|"
                 r"abuso_de_poder_economico|abuso_do_poder_economico|poder_economico|doacao|fonte_vedada|"
                 r"origem_nao_identificada|fundo_especial|fefc|fundo_partidario|recursos_financeiros|caixa|"
                 r"falsidade_ideologica|art_30_a|30_a")


def ler_zip(zp):
    z = zipfile.ZipFile(zp)
    csvs = sorted([n for n in z.namelist() if n.lower().endswith((".csv", ".txt"))], key=lambda n: z.getinfo(n).file_size, reverse=True)
    if not csvs:
        return None, []
    with z.open(csvs[0]) as f:
        df = pd.read_csv(io.TextIOWrapper(f, encoding="latin1"), sep=";", dtype=str, on_bad_lines="skip")
    return df, z.namelist()


def main():
    esc = json.load(open(os.path.join(SAIDA, "escolhas.json"), encoding="utf-8"))["processual"]
    classes, assuntos, fin, decs, colunas = [], [], [], [], {}
    for ano_s, info in sorted(esc.items()):
        ano = int(ano_s)
        try:
            zp = baixar_arquivo(info["url"], os.path.join(TMP, os.path.basename(info["url"])))
            df, nomes = ler_zip(zp)
            os.remove(zp)
        except Exception as e:
            log("processual", ano=ano, erro=f"{type(e).__name__}: {e}"); continue
        if df is None:
            log("processual", ano=ano, erro="zip sem CSV", nomes=nomes); continue
        colunas[ano] = list(df.columns)
        cl = "DS_CLASSE" if "DS_CLASSE" in df else next((c for c in df if "CLASSE" in c), None)
        asu = "DS_ASSUNTO_PRINCIPAL" if "DS_ASSUNTO_PRINCIPAL" in df else next((c for c in df if "ASSUNTO" in c), None)
        inst = "NR_INSTANCIA" if "NR_INSTANCIA" in df else None
        uf = "SG_UF_TRIBUNAL" if "SG_UF_TRIBUNAL" in df else next((c for c in df if c.startswith("SG_UF")), None)
        aut = "DT_AUTUACAO" if "DT_AUTUACAO" in df else None
        classes.append(df[cl].fillna("?").value_counts().rename_axis("classe").reset_index(name="processos").assign(eleicao=ano))
        assuntos.append(df[asu].fillna("?").value_counts().rename_axis("assunto").reset_index(name="processos").assign(eleicao=ano))
        alvo = df[cl].fillna("").map(norm).str.contains(FIN) | df[asu].fillna("").map(norm).str.contains(FIN)
        sub = df[alvo].copy()
        sub["_ano_autuacao"] = sub[aut].str[-4:].where(sub[aut].str.contains("/", na=False), sub[aut].str[:4]) if aut else ""
        keys = [k for k in (inst, cl, asu, uf) if k] + ["_ano_autuacao"]
        g = sub.groupby(keys, dropna=False).size().reset_index(name="processos")
        g.columns = [{inst: "instancia", cl: "classe", asu: "assunto", uf: "uf", "_ano_autuacao": "ano_autuacao"}.get(c, c) for c in g.columns]
        g.insert(0, "eleicao", ano); fin.append(g)
        log("processual", ano=ano, processos=len(df), financiamento=len(sub))
        # decisões
        try:
            zd = baixar_arquivo(info["decisoes"], os.path.join(TMP, os.path.basename(info["decisoes"])))
            dd, _ = ler_zip(zd); os.remove(zd)
            colunas[f"{ano}_decisoes"] = list(dd.columns)
            chave = "NR_PROCESSO"
            dd = dd[dd[chave].isin(set(sub[chave]))] if chave in dd and chave in sub else dd.iloc[0:0]
            dd = dd.merge(sub[[chave, cl]].drop_duplicates(chave), on=chave, how="left")
            for c in [c for c in dd.columns if c.startswith("DS_") or c.startswith("TP_") or c.startswith("NM_TIPO")]:
                if c == cl:
                    continue
                vc = dd.groupby([cl, c], dropna=False).size().reset_index(name="decisoes")
                vc.columns = ["classe", "valor", "decisoes"]; vc.insert(1, "coluna", c); vc.insert(0, "eleicao", ano)
                decs.append(vc)
        except Exception as e:
            log("processual", ano=ano, decisoes_erro=f"{type(e).__name__}: {e}")
    for nome, partes in [("proc_classes.csv", classes), ("proc_assuntos.csv", assuntos),
                         ("proc_financiamento.csv", fin), ("proc_fin_decisoes.csv", decs)]:
        if partes:
            pd.concat(partes).to_csv(os.path.join(SAIDA, nome), index=False)
    json.dump(colunas, open(os.path.join(SAIDA, "proc_colunas.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
