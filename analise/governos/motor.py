#!/usr/bin/env python3
"""Motor das páginas estaduais: identifica campanhas ao governo nas partes dos processos originários do TRE
(SIG/TSE, grupo Processual) e calcula volume, resultados (DataJud), 2º turno, velocidade, liminares e juízes."""
import re, unicodedata, datetime as dt, pandas as pd, numpy as np
from scipy.stats import fisher_exact

D = "dados/governos"  # P/D/X{ano}.csv.gz (ramo trabalho-tres) e cand.csv (ramo trabalho-candidatos)
DJ = "dados/derivados/datajud_tres_status.csv"
ELEI = {2018: ("2018-10-07", "2018-10-28"), 2022: ("2022-10-02", "2022-10-30"), 2026: ("2026-10-04", "2026-10-25")}
INICIO = "-07-20"
GENERICOS = {"PARTIDO ISOLADO", "FEDERACAO", "#NULO", "#NULO#", ""}
PARTIDOS = {
 "PL": ["PARTIDO LIBERAL", "PARTIDO DA REPUBLICA"], "PR": ["PARTIDO DA REPUBLICA"], "PT": ["PARTIDO DOS TRABALHADORES"],
 "PSD": ["PARTIDO SOCIAL DEMOCRATICO"], "PSB": ["PARTIDO SOCIALISTA BRASILEIRO"], "PSDB": ["PARTIDO DA SOCIAL DEMOCRACIA BRASILEIRA"],
 "MDB": ["MOVIMENTO DEMOCRATICO BRASILEIRO"], "PP": ["PROGRESSISTAS", "PARTIDO PROGRESSISTA"], "REPUBLICANOS": ["REPUBLICANOS"],
 "PRB": ["PARTIDO REPUBLICANO BRASILEIRO", "REPUBLICANOS"], "PODE": ["PODEMOS"], "NOVO": ["PARTIDO NOVO"], "UNIAO": ["UNIAO BRASIL"],
 "UNIÃO": ["UNIAO BRASIL"], "PDT": ["PARTIDO DEMOCRATICO TRABALHISTA"], "PSOL": ["PARTIDO SOCIALISMO E LIBERDADE"],
 "DEM": ["DEMOCRATAS"], "PSC": ["PARTIDO SOCIAL CRISTAO"], "PV": ["PARTIDO VERDE"], "AVANTE": ["AVANTE"],
 "SOLIDARIEDADE": ["SOLIDARIEDADE"], "CIDADANIA": ["CIDADANIA"], "PPS": ["PARTIDO POPULAR SOCIALISTA"],
 "PROS": ["PARTIDO REPUBLICANO DA ORDEM SOCIAL"], "PRP": ["PARTIDO REPUBLICANO PROGRESSISTA"], "PTB": ["PARTIDO TRABALHISTA BRASILEIRO"],
 "PSL": ["PARTIDO SOCIAL LIBERAL"], "MOBILIZA": ["MOBILIZACAO NACIONAL"], "PMN": ["MOBILIZACAO NACIONAL"], "AGIR": ["AGIR"],
 "PCO": ["PARTIDO DA CAUSA OPERARIA"], "PSTU": ["PARTIDO SOCIALISTA DOS TRABALHADORES UNIFICADO"], "UP": ["UNIDADE POPULAR"],
 "PRTB": ["PARTIDO RENOVADOR TRABALHISTA BRASILEIRO"], "REDE": ["REDE SUSTENTABILIDADE"], "PC do B": ["PARTIDO COMUNISTA DO BRASIL"],
 "PCB": ["PARTIDO COMUNISTA BRASILEIRO"], "PATRIOTA": ["PATRIOTA"], "PATRI": ["PATRIOTA"], "DC": ["DEMOCRACIA CRISTA"], "PRD": ["PARTIDO RENOVACAO DEMOCRATICA"],
 "PMB": ["PARTIDO DA MULHER BRASILEIRA"], "PHS": ["PARTIDO HUMANISTA DA SOLIDARIEDADE"], "PPL": ["PARTIDO PATRIA LIVRE"], "PSDC": ["DEMOCRACIA CRISTA"],
}
PREP = {"da", "de", "do", "das", "dos", "e"}

def N(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper()
    s = re.sub(r"[^A-Z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def titulo(s):
    s = re.sub(r"\bACM\b", "Acm", str(s))
    return re.sub(r"\bAcm\b", "ACM", " ".join(w.lower() if w.lower() in PREP and i else w.capitalize() for i, w in enumerate(str(s).lower().split())))

def rotulo_partido(sg):
    return {"PODE": "Podemos", "NOVO": "Novo", "UNIÃO": "União", "REPUBLICANOS": "Republicanos", "SOLIDARIEDADE": "Solidariedade",
            "AVANTE": "Avante", "CIDADANIA": "Cidadania", "MOBILIZA": "Mobiliza", "AGIR": "Agir", "PATRIOTA": "Patriota"}.get(sg, sg)

def data(s):
    return pd.to_datetime(s, format="%d/%m/%Y", errors="coerce")

def campanhas(uf, ano):
    c = pd.read_csv(f"{D}/cand.csv", dtype=str).fillna("")
    c = c[(c.SG_UF == uf) & (c.ANO_ELEICAO == str(ano))]
    out = {}
    for _, g in c[c.DS_CARGO == "GOVERNADOR"].drop_duplicates("SQ_CANDIDATO").iterrows():
        vice = c[(c.DS_CARGO == "VICE-GOVERNADOR") & (c.SQ_COLIGACAO == g.SQ_COLIGACAO) & (c.NR_TURNO == "1")]
        nomes = [N(g.NM_CANDIDATO)] + [N(v) for v in vice.NM_CANDIDATO]
        cnpj = [f"ELEICAO {ano} {n} GOVERNADOR" for n in nomes[:1]] + [f"ELEICAO {ano} {n} VICE GOVERNADOR" for n in nomes[1:]]
        col = N(g.NM_COLIGACAO)
        col = "" if col in GENERICOS or col.startswith("FEDERACAO") else col
        t2 = c[(c.SQ_CANDIDATO == g.SQ_CANDIDATO) & (c.NR_TURNO == "2")]
        sit2 = t2.DS_SIT_TOT_TURNO.iloc[0] if len(t2) else ""
        sit1 = c[(c.SQ_CANDIDATO == g.SQ_CANDIDATO) & (c.NR_TURNO == "1")].DS_SIT_TOT_TURNO.iloc[0]
        rot = f"{titulo(g.NM_URNA_CANDIDATO)} ({rotulo_partido(g.SG_PARTIDO)})"
        out[rot] = dict(nomes=set(nomes), cnpj=set(cnpj), col=col, partido=g.SG_PARTIDO,
                        alias=[N(a) for a in PARTIDOS.get(g.SG_PARTIDO, [])], segundo=bool(len(t2)),
                        eleito=(sit2 or sit1) == "ELEITO", titular=g.NM_CANDIDATO, vices=list(vice.NM_CANDIDATO), coligacao=g.NM_COLIGACAO)
    return out

def casa(nome, cp):
    """Retorna 'forte', 'fraco' ou None para uma parte e uma campanha."""
    n = N(nome)
    if n in cp["nomes"] or n in cp["cnpj"]: return "forte"
    col = cp["col"]
    if col and re.match(r"(\d+ )?(COLIGACAO )?" + re.escape(col) + r"( |$)", n): return "forte"
    if "MUNICIPAL" in n: return None
    if any(re.search(r"(^| )" + re.escape(a) + r"( |$)", n) for a in cp["alias"]): return "fraco"
    sg = N(cp["partido"])
    if n == sg or re.match(re.escape(sg) + r" (ESTADUAL|DIRETORIO|DIRECAO|DISTRITO|REGIONAL|COMISSAO|BAHIA|RIO|SAO|MINAS|ESPIRITO|ESTADO|[A-Z]{2}$)", n): return "fraco"
    return None

MP = re.compile(r"PROCURADOR(IA)? REGIONAL ELEITORAL|MINISTERIO PUBLICO|PROMOTOR")

def base(uf, ano):
    P = pd.read_csv(f"{D}/P{ano}.csv.gz", dtype=str)
    P = P[(P.SG_UF_TRIBUNAL == uf) & (P.NR_INSTANCIA_ORIGEM == "2")].copy()
    P["aut"] = data(P.DT_AUTUACAO)
    t1, t2 = map(pd.Timestamp, ELEI[ano])
    P = P[(P.aut >= pd.Timestamp(f"{ano}{INICIO}")) & (P.aut <= t2)]
    X = pd.read_csv(f"{D}/X{ano}.csv.gz", dtype=str)
    X = X[X.NR_PROCESSO.isin(P.NR_PROCESSO) & (X.NR_INSTANCIA == "2") & ~X.TP_PARTE.isin(["ADVOGADO", "ADVOGADA", "FISCAL DA LEI"])]
    X = X[X.DS_POLO.isin(["Pólo ativo", "Pólo passivo"])]
    cps = campanhas(uf, ano)
    tem2 = any(c["segundo"] for c in cps.values())
    nomes = X.NM_PARTE.dropna().unique()
    mapa = {}
    for nm in nomes:
        r = [(k, casa(nm, cp)) for k, cp in cps.items()]
        r = [(k, f) for k, f in r if f]
        if r: mapa[nm] = r
    linhas = []
    for proc, g in X.groupby("NR_PROCESSO"):
        lados = {"Pólo ativo": {}, "Pólo passivo": {}}
        forte = False; mp_ativo = False
        for _, x in g.iterrows():
            if x.DS_POLO == "Pólo ativo" and MP.search(N(x.NM_PARTE)): mp_ativo = True
            for k, f in mapa.get(x.NM_PARTE, []):
                lados[x.DS_POLO][k] = lados[x.DS_POLO].get(k) or f
                if f == "forte": forte = True
        if not forte: continue
        a, p = set(lados["Pólo ativo"]), set(lados["Pólo passivo"])
        a, p = a - p, p - a  # campanha nos dois polos não conta
        if not a and not p: continue
        linhas.append(dict(NR_PROCESSO=proc, autores=sorted(a), reus=sorted(p), mp=mp_ativo))
    C = pd.DataFrame(linhas)
    if C.empty: return C, cps, tem2
    C = C.merge(P[["NR_PROCESSO", "aut", "DS_CLASSE", "NM_RELATOR"]], on="NR_PROCESSO")
    C["turno"] = np.where(C.aut <= t1, "1º turno", "2º turno")
    if not tem2: C = C[C.turno == "1º turno"]
    Dd = pd.read_csv(f"{D}/D{ano}.csv.gz", dtype=str)
    Dd = Dd[Dd.NR_PROCESSO.isin(C.NR_PROCESSO) & Dd.DS_TIPO_DECISAO.isin(["Decisão", "Sentença", "Acórdão"])].copy()
    Dd["dt"] = data(Dd.DT_DECISAO)
    Dd = Dd.sort_values(["dt", "SQ_DECISAO"])
    prim = Dd.groupby("NR_PROCESSO").dt.min()
    mono = Dd[Dd.DS_TIPO_DECISAO == "Decisão"].groupby("NR_PROCESSO").NM_AUTOR_DECISAO.first()
    C["dias"] = (C.NR_PROCESSO.map(prim) - C.aut).dt.days
    C["juiz"] = C.NR_PROCESSO.map(mono).fillna(C.NM_RELATOR).map(titulo)
    dj = pd.read_csv(DJ, dtype=str).drop_duplicates("numero_cnj", keep="last").set_index("numero_cnj")
    C["dj"] = C.NR_PROCESSO.map(dj.encontrado).eq("sim")
    C["res"] = C.NR_PROCESSO.map(dj.resultado_1o)
    C["lim_dec"] = C.NR_PROCESSO.map(dj.lim_dec).eq("sim")
    C["lim_conc"] = C.NR_PROCESSO.map(dj.lim_conc).eq("sim")
    return C.reset_index(drop=True), cps, tem2

def fisher(a, n1, b, n2):
    if n1 == 0 or n2 == 0: return None
    return fisher_exact([[a, n1 - a], [b, n2 - b]])[1]

VENCE = {"procedência", "procedência em parte"}; PERDE = {"improcedência", "não provimento"}; SEM = {"perda do objeto"}

def analisar(uf, ano):
    C, cps, tem2 = base(uf, ano)
    R = dict(uf=uf, ano=ano, cps=cps, tem2=tem2, C=C)
    if C.empty: return R
    vol = []
    for k in cps:
        mov = C[C.autores.map(lambda a: k in a)]; sof = C[C.reus.map(lambda r: k in r)]
        if len(mov) + len(sof) < 3: continue
        res = mov.res.fillna("")
        rs = sof.res.fillna("")
        vol.append(dict(camp=k, mov=len(mov), contra=int(mov.reus.map(lambda r: any(x != k for x in r)).sum()), sof=len(sof),
                        de=int(sof.autores.map(lambda a: any(x != k for x in a)).sum()), mp=int(sof.mp.sum()),
                        venc=int(res.isin(VENCE).sum()), perd=int(res.isin(PERDE).sum()), semm=int(res.isin(SEM).sum()),
                        lim_c=int(mov.lim_conc.sum()), lim_d=int(mov.lim_dec.sum()),
                        cond=int(rs.isin(VENCE).sum()), absol=int(rs.isin(PERDE).sum()),
                        m1=int((mov.turno == "1º turno").sum()), m2=int((mov.turno == "2º turno").sum())))
    V = pd.DataFrame(vol).sort_values(["mov", "sof"], ascending=False) if vol else pd.DataFrame()
    R["vol"] = V
    R["cob"] = C.dj.mean()
    # par principal
    fin = [k for k, c in cps.items() if c["segundo"]]
    if len(fin) == 2: par = fin
    else:
        el = [k for k, c in cps.items() if c["eleito"]]
        el = el[0] if el else (V.camp.iloc[0] if len(V) else None)
        cont = {}
        for _, r in C.iterrows():
            if el in r.autores:
                for x in r.reus: cont[x] = cont.get(x, 0) + 1
            if el in r.reus:
                for x in r.autores: cont[x] = cont.get(x, 0) + 1
        cont.pop(el, None)
        par = [el, max(cont, key=cont.get)] if cont else [el]
    R["par"] = par
    if len(par) == 2:
        a, b = par
        ab = C[C.autores.map(lambda x: a in x) & C.reus.map(lambda x: b in x)].assign(dir=f"{a} → {b}", autor=a)
        ba = C[C.autores.map(lambda x: b in x) & C.reus.map(lambda x: a in x)].assign(dir=f"{b} → {a}", autor=b)
        R["pp"] = pd.concat([ab, ba])
    return R

if __name__ == "__main__":
    for ano in (2018, 2022, 2026):
        R = analisar("RJ", ano)
        print(ano, R["par"]); print(R["vol"][["camp", "mov", "contra", "sof", "de", "mp"]].to_string())
