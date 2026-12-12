#!/usr/bin/env python3
"""Agrega as receitas de campanha dos candidatos, por eleição, a partir dos pacotes de
prestação de contas do TSE escolhidos em descobrir.py.

Saídas em dados/financiamento/ (uma linha por eleição e recorte):
  receitas_categoria.csv   – total e nº de lançamentos por categoria de origem
  receitas_cargo.csv       – cargo × categoria
  pj_concentracao.csv      – concentração das doações de pessoas jurídicas (por raiz de CNPJ)
  pj_maiores.csv           – 50 maiores grupos doadores (raiz de CNPJ) por eleição
  pj_setores.csv           – doações de PJ por setor econômico / CNAE do doador
  candidatos_receitas_<ano>.csv.gz – receita por candidato (para cruzar com votos)
  colunas_<ano>.json       – cabeçalhos e amostra do arquivo lido (auditoria)

Categorias: a doação de empresa repassada por partido ou candidato é atribuída à empresa
quando o arquivo traz o doador originário (caso de 2014), para não esconder o dinheiro
empresarial que passava pelos diretórios.
"""
import argparse, glob, gzip, io, json, os, re, zipfile
import numpy as np, pandas as pd
from comum import SAIDA, TMP, baixar_arquivo, log, norm


def achar(cols, *padroes, evitar=()):
    for p in padroes:
        for c in cols:
            if re.search(p, c) and not any(re.search(e, c) for e in evitar):
                return c
    return None


def valor(s):
    s = s.fillna("").astype(str).str.strip()
    virg = s.str.contains(",")
    s = s.where(~virg, s.str.replace(".", "", regex=False).str.replace(",", ".", regex=False))
    return pd.to_numeric(s, errors="coerce").fillna(0.0)


def so_dig(s):
    return s.fillna("").astype(str).str.replace(r"\D", "", regex=True)


def categoria(df, c, ano):
    org = df[c["origem"]].map(norm) if c["origem"] else pd.Series("", index=df.index)
    fon = df[c["fonte"]].map(norm) if c["fonte"] else pd.Series("", index=df.index)
    torig = df[c["tipo_orig"]].map(norm) if c["tipo_orig"] else pd.Series("", index=df.index)
    doc_orig = so_dig(df[c["doc_orig"]]) if c["doc_orig"] else pd.Series("", index=df.index)
    # inferência pelo tamanho do documento só antes de 2016: depois da proibição, um CNPJ
    # originário é de partido ou de candidato, não de empresa
    pelo_doc = ano < 2016
    nat_orig = np.where(torig.str.contains("jurid") | (pelo_doc & torig.eq("") & doc_orig.str.len().eq(14)), "pj",
               np.where(torig.str.contains("fisic") | (pelo_doc & torig.eq("") & doc_orig.str.len().eq(11)), "pf", ""))
    transf = org.str.contains("partid|candidat|comit")
    cat = np.select(
        [org.str.contains("jurid"),
         fon.str.contains("especial|fefc"),
         fon.str.contains("partidar"),
         transf & (nat_orig == "pj"),
         org.str.contains("propri"),
         org.str.contains("fisic|internet|coletivo"),
         transf & (nat_orig == "pf"),
         transf,
         org.str.contains("nao_identif|origem_nao")],
        ["PJ direta", "FEFC", "Fundo Partidário", "PJ via partido/candidato", "Recursos próprios",
         "Pessoa física", "PF via partido/candidato", "Transferência sem origem informada", "Origem não identificada"],
        default="Outros")
    return pd.Series(cat, index=df.index)


def membros(z):
    nomes = [n for n in z.namelist() if re.search(r"receita", n, re.I) and re.search(r"candidat", n, re.I)
             and n.lower().endswith((".csv", ".txt"))]
    princ = [n for n in nomes if not re.search(r"originario", n, re.I)]
    brasil = [n for n in princ if re.search(r"brasil|_br\.", n, re.I)]
    return brasil[:1] or princ


def gini(x):
    x = np.sort(np.asarray(x, dtype=float)); x = x[x > 0]
    if len(x) == 0:
        return np.nan
    n = len(x); return float((2 * np.arange(1, n + 1) - n - 1).dot(x) / (n * x.sum()))


def processar(ano, url):
    zp = baixar_arquivo(url, os.path.join(TMP, os.path.basename(url)))
    z = zipfile.ZipFile(zp)
    arqs = membros(z)
    log("receitas", ano=ano, arquivos=arqs, todos=[n for n in z.namelist()][:80])
    if not arqs:
        return None
    partes_cat, partes_cargo, pj_rows, cand_rows, setor_rows = [], [], [], [], []
    amostra = None
    for nome in arqs:
        with z.open(nome) as fbin:
            leitor = pd.read_csv(io.TextIOWrapper(fbin, encoding="latin1"), sep=";", dtype=str, chunksize=400_000,
                                 on_bad_lines="skip", quotechar='"')
            for ch in leitor:
                ch.columns = [norm(c) for c in ch.columns]
                cols = list(ch.columns)
                c = {"valor": achar(cols, r"^vr_receita$", r"valor_receita", r"^valor"),
                     "origem": achar(cols, r"ds_origem_receita", r"^tipo_receita", r"origem"),
                     "fonte": achar(cols, r"ds_fonte_receita", r"fonte_recurso", r"fonte"),
                     "doc": achar(cols, r"cpf_cnpj_doador$", r"cpf_cnpj_do_doador$", evitar=(r"originario",)),
                     "nome": achar(cols, r"^nm_doador$", r"nome_do_doador$", evitar=(r"originario", r"receita_federal")),
                     "doc_orig": achar(cols, r"cpf_cnpj_doador_originario", r"cpf_cnpj_do_doador_originario"),
                     "nome_orig": achar(cols, r"nm_doador_originario$", r"nome_do_doador_originario$"),
                     "tipo_orig": achar(cols, r"tp_doador_originario", r"tipo_doador_originario", r"ds_tipo_doador_originario"),
                     "setor": achar(cols, r"ds_cnae_doador$", r"setor_economico_do_doador$", r"cnae_doador", evitar=(r"originario",)),
                     "setor_orig": achar(cols, r"cnae_doador_originario", r"setor_economico_do_doador_originario"),
                     "cargo": achar(cols, r"^ds_cargo$", r"^cargo$"),
                     "sq": achar(cols, r"sq_candidato", r"sequencial_candidato"),
                     "uf": achar(cols, r"^sg_uf$", r"^uf$"),
                     "partido": achar(cols, r"^sg_partido$", r"sigla_partido$")}
                if amostra is None:
                    amostra = {"colunas": cols, "mapa": c, "amostra": ch.head(3).to_dict("records")}
                if not c["valor"]:
                    log("receitas", ano=ano, erro="coluna de valor não encontrada", colunas=cols); return None
                ch["_v"] = valor(ch[c["valor"]])
                ch["_cat"] = categoria(ch, c, ano)
                ch["_cargo"] = ch[c["cargo"]].fillna("?") if c["cargo"] else "?"
                partes_cat.append(ch.groupby("_cat")["_v"].agg(["sum", "count"]))
                partes_cargo.append(ch.groupby(["_cargo", "_cat"])["_v"].sum())
                pj = ch[ch["_cat"].isin(["PJ direta", "PJ via partido/candidato"])].copy()
                if len(pj):
                    usa_orig = pj["_cat"].eq("PJ via partido/candidato")
                    docs = so_dig(pj[c["doc"]]) if c["doc"] else pd.Series("", index=pj.index)
                    if c["doc_orig"]:
                        docs = docs.where(~usa_orig, so_dig(pj[c["doc_orig"]]))
                    vazio = pd.Series("", index=pj.index)
                    nomes = pj[c["nome"]] if c["nome"] else vazio
                    if c["nome_orig"]:
                        nomes = nomes.where(~usa_orig, pj[c["nome_orig"]])
                    setores = pj[c["setor"]] if c["setor"] else vazio
                    if c["setor_orig"]:
                        setores = setores.where(~usa_orig, pj[c["setor_orig"]])
                    pj_rows.append(pd.DataFrame({"raiz": docs.str[:8], "nome": nomes, "setor": setores, "v": pj["_v"], "via": usa_orig}))
                if c["sq"]:
                    g = ch.assign(_pj=ch["_v"].where(ch["_cat"].str.startswith("PJ"), 0.0),
                                  _pub=ch["_v"].where(ch["_cat"].isin(["FEFC", "Fundo Partidário"]), 0.0))
                    keys = [k for k in (c["sq"], c["uf"], c["partido"]) if k] + ["_cargo"]
                    cand_rows.append(g.groupby(keys)[["_v", "_pj", "_pub"]].sum())
    z.close()
    with open(os.path.join(SAIDA, f"colunas_{ano}.json"), "w", encoding="utf-8") as f:
        json.dump(amostra, f, ensure_ascii=False, indent=1, default=str)
    cat = pd.concat(partes_cat).groupby(level=0).sum().reset_index().rename(columns={"_cat": "categoria", "sum": "valor", "count": "lancamentos"})
    cat.insert(0, "ano", ano)
    cargo = pd.concat(partes_cargo).groupby(level=[0, 1]).sum().reset_index().rename(columns={"_cargo": "cargo", "_cat": "categoria", "_v": "valor"})
    cargo.insert(0, "ano", ano)
    conc = maiores = setores = None
    if pj_rows:
        P = pd.concat(pj_rows)
        por = P.groupby("raiz").agg(valor=("v", "sum"), nome=("nome", lambda s: s.mode().iat[0] if len(s.mode()) else ""),
                                     via_partido=("via", "mean")).sort_values("valor", ascending=False)
        tot = por.valor.sum(); n = len(por); k1 = max(1, int(round(n * 0.01)))
        conc = pd.DataFrame([{"ano": ano, "doadores_pj_raiz_cnpj": n, "total_pj": tot,
                              "pct_top1pct": por.valor.iloc[:k1].sum() / tot, "n_top1pct": k1,
                              "pct_top10": por.valor.iloc[:10].sum() / tot, "pct_top100": por.valor.iloc[:100].sum() / tot,
                              "pct_top10pct": por.valor.iloc[:max(1, int(round(n * 0.1)))].sum() / tot,
                              "gini": gini(por.valor), "hhi": float(((por.valor / tot) ** 2).sum()),
                              "pct_via_partido": float(P.loc[P.via, "v"].sum() / P.v.sum())}])
        maiores = por.head(50).reset_index(); maiores.insert(0, "ano", ano); maiores["pct"] = maiores.valor / tot
        setores = P.groupby("setor")["v"].sum().sort_values(ascending=False).reset_index().rename(columns={"v": "valor"})
        setores.insert(0, "ano", ano); setores["pct"] = setores.valor / tot
    if cand_rows:
        cd = pd.concat(cand_rows).groupby(level=list(range(cand_rows[0].index.nlevels))).sum().reset_index()
        cd.columns = [str(x) for x in cd.columns]
        cd.to_csv(os.path.join(SAIDA, f"candidatos_receitas_{ano}.csv.gz"), index=False, compression="gzip")
    os.remove(zp)
    return cat, cargo, conc, maiores, setores


def gravar(nome, df, ano):
    p = os.path.join(SAIDA, nome)
    if os.path.exists(p):
        velho = pd.read_csv(p); velho = velho[velho["ano"] != ano]
        df = pd.concat([velho, df])
    df.to_csv(p, index=False)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--anos", nargs="*", type=int)
    a = ap.parse_args()
    esc = json.load(open(os.path.join(SAIDA, "escolhas.json"), encoding="utf-8"))["prestacao_contas"]
    for ano_s, info in sorted(esc.items()):
        ano = int(ano_s)
        if a.anos and ano not in a.anos:
            continue
        try:
            res = processar(ano, info["url"])
        except Exception as e:
            log("receitas", ano=ano, erro=f"{type(e).__name__}: {e}"); continue
        if not res:
            continue
        for nome, df in zip(["receitas_categoria.csv", "receitas_cargo.csv", "pj_concentracao.csv", "pj_maiores.csv", "pj_setores.csv"], res):
            if df is not None:
                gravar(nome, df, ano)
        log("receitas", ano=ano, ok=True, fonte=info)


if __name__ == "__main__":
    main()
