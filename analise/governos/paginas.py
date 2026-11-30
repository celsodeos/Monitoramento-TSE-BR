#!/usr/bin/env python3
"""Gera as páginas estaduais (HTML) a partir do motor. Uso: python paginas.py RJ SP MG DF ES BA"""
import sys, html, pandas as pd, numpy as np
import motor as m

NOMES = {"RJ": "do Rio de Janeiro", "SP": "de São Paulo", "MG": "de Minas Gerais", "DF": "do Distrito Federal",
         "ES": "do Espírito Santo", "BA": "da Bahia"}
CL = {"REPRESENTAÇÃO": "Representação", "DIREITO DE RESPOSTA": "Direito de resposta", "REPRESENTAÇÃO ESPECIAL": "Representação especial",
      "NOTÍCIA DE IRREGULARIDADE EM PROPAGANDA ELEITORAL": "Notícia de irregularidade", "AÇÃO DE INVESTIGAÇÃO JUDICIAL ELEITORAL": "AIJE",
      "TUTELA CAUTELAR ANTECEDENTE": "Tutela cautelar antecedente"}
CSS = open("analise/governos/estilo.css").read()

def pc(x, n): return "—" if not n else f"{100*x/n:.1f}%".replace(".", ",")
def f3(p): return "" if p is None else ("< 0,001" if p < 0.001 else f"{p:.3f}".replace(".", ","))
def e(s): return html.escape(str(s))
def tab(cab, linhas, cls="tab"):
    return (f'<div class="{cls}"><table>\n<thead><tr>' + "".join(f"<th>{c}</th>" for c in cab) + "</tr></thead>\n<tbody>"
            + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in l) + "</tr>" for l in linhas) + "</tbody>\n</table></div>")

def dias_periodo(ano, turno):
    t1, t2 = map(pd.Timestamp, m.ELEI[ano])
    return (t1 - pd.Timestamp(f"{ano}-07-20")).days + 1 if turno == 1 else (t2 - t1).days

def pagina(uf, extra=""):
    RS = {a: m.analisar(uf, a) for a in (2018, 2022, 2026)}
    S1, S2, S3, S4, S5, S6, sint = [], [], [], [], [], [], []
    lista = []
    for a, R in RS.items():
        V = R.get("vol", pd.DataFrame())
        for _, v in V.iterrows():
            S1.append([a, e(v.camp), f"<b>{v.mov}</b>", v.contra, f"<b>{v.sof}</b>", v.de, v.mp])
            if v.mov or v.sof:
                mer = v.venc + v.perd; ms = v.cond + v.absol
                S2.append([a, e(v.camp), v.mov, v.venc, v.perd, v.semm, v.mov - v.venc - v.perd - v.semm,
                           f"<b>{pc(v.venc, mer)}</b>", f"{v.lim_c} de {v.lim_d}", v.sof, v.cond, v.absol, pc(v.cond, ms)])
        if len(V):
            top = V.iloc[0]
            sint_q = f"{a}: {e(top.camp)} moveu {top.mov}"
        else: sint_q = None
        R["sint_q"] = sint_q
        if R["tem2"] and len(V):
            d1, d2 = dias_periodo(a, 1), dias_periodo(a, 2)
            for _, v in V.sort_values("camp").iterrows():
                if v.m1 + v.m2 == 0: continue
                r1, r2 = v.m1 / d1, v.m2 / d2
                S3.append([a, e(v.camp), v.m1, f"{r1:.2f}".replace(".", ","), v.m2, f"{r2:.2f}".replace(".", ","),
                           (f"{r2/r1:.1f}×".replace(".", ",") if r1 else "—")])
            C = R["C"][R["C"].autores.map(len) > 0]; t1 = (C.turno == "1º turno").sum(); t2 = (C.turno == "2º turno").sum()
            r1, r2 = t1 / d1, t2 / d2
            S3.append([a, "<b>Todas as campanhas</b>", t1, f"{r1:.2f}".replace(".", ","), t2, f"{r2:.2f}".replace(".", ","),
                       f"<b>{r2/r1:.1f}×</b>".replace(".", ",") if r1 else "—"])
            R["sint2"] = f"{a}: {t1} ações em {d1} dias de 1º turno, {t2} em {d2} dias de 2º turno ({r2/r1:.1f}× por dia)".replace(".", ",")
        pp = R.get("pp")
        if pp is None or pp.empty: continue
        a_, b_ = R["par"]
        grupos = [("", pp)] if not R["tem2"] else [(f" · {t}", g) for t, g in pp.groupby("turno")]
        for rot, g in grupos:
            sub = {}
            for d in (f"{a_} → {b_}", f"{b_} → {a_}"):
                x = g[g.dir == d]; n = len(x); k3 = int((x.dias <= 3).sum()); k10 = int((x.dias <= 10).sum())
                sub[d] = (n, k3, x)
            (n1, k1, _), (n2, k2, _) = sub.values()
            p = m.fisher(k1, n1, k2, n2)
            for i, (d, (n, k3, x)) in enumerate(sub.items()):
                med = x.dias.median()
                S4.append([f"{a}{rot}", e(d), n, f"{k3} ({pc(k3, n)})", f"{int((x.dias <= 10).sum())} ({pc((x.dias <= 10).sum(), n)})",
                           "—" if pd.isna(med) else f"{med:.1f}".replace(".", ","), int(x.dias.isna().sum()), f3(p) if i == 0 else ""])
                if a == 2026 or True:
                    pass
            R.setdefault("vel", []).append((rot, sub, p))
            l1 = sub[f"{a_} → {b_}"][2]; l2 = sub[f"{b_} → {a_}"][2]
            c1, c2 = int(l1.lim_conc.sum()), int(l2.lim_conc.sum())
            pl = m.fisher(c1, len(l1), c2, len(l2))
            for i, (d, x) in enumerate(((f"{a_} → {b_}", l1), (f"{b_} → {a_}", l2))):
                if not x.dj.any(): continue
                S5.append([f"{a}{rot}", e(d), len(x), int(x.dj.sum()), f"{int(x.lim_dec.sum())} ({pc(x.lim_dec.sum(), x.dj.sum())})",
                           f"{int(x.lim_conc.sum())} ({pc(x.lim_conc.sum(), x.dj.sum())})", f3(pl) if i == 0 else ""])
        if a == 2026:
            for j, g in pp.groupby("juiz"):
                cel = []
                for au in (a_, b_):
                    x = g[g.autor == au]
                    cel.append(f"{e(au)}: <b>{len(x)}</b>" + (f" <span class='q'>({int((x.dias <= 3).sum())} em até 3 dias)</span>" if len(x) else ""))
                S6.append([e(j)] + cel)
            for _, r in pp.sort_values("aut").iterrows():
                lim = "sim (concedida)" if r.lim_conc else ("sim" if r.lim_dec else ("não" if r.dj else "—"))
                lista.append([f'<a href="https://consultaunificadapje.tse.jus.br/#/public/resultado/{r.NR_PROCESSO}">{r.NR_PROCESSO}</a>',
                              CL.get(r.DS_CLASSE, r.DS_CLASSE), r.aut.strftime("%d/%m"), r.turno, e(r.autor), e(r.juiz),
                              "—" if pd.isna(r.dias) else int(r.dias), lim, r.res if isinstance(r.res, str) else "—"])
    # síntese
    li = []
    q = [RS[a]["sint_q"] for a in RS if RS[a].get("sint_q")]
    if q: li.append("<b>Quem mais processou.</b> " + "; ".join(q) + ".")
    s2 = [RS[a]["sint2"] for a in RS if RS[a].get("sint2")]
    if s2: li.append("<b>2º turno.</b> " + "; ".join(s2) + ".")
    vv = []
    for a, R in RS.items():
        for rot, sub, p in R.get("vel", []):
            n = sum(v[0] for v in sub.values()); k = sum(v[1] for v in sub.values())
            vv.append(f"{a}{rot}: {pc(k, n)} em até 3 dias " + (f"(Fisher entre os lados, p {f3(p) if f3(p).startswith("<") else "= " + f3(p)})" if p is not None else "(só um lado moveu ações)"))
    if vv: li.append("<b>Velocidade entre as duas principais campanhas.</b> " + "; ".join(vv) + ".")
    cob = "; ".join(f"{a}: {pc(R.get('cob', 0) * 100, 100)}" for a, R in RS.items() if "cob" in R)
    pares = []
    for a, R in RS.items():
        if "par" in R and len(R["par"]) == 2:
            fin = "finalistas do 2º turno" if R["tem2"] else "eleito e principal adversário no TRE"
            pares.append(f"{a}: {e(R['par'][0])} × {e(R['par'][1])} ({fin})")
    C26 = RS[2026].get("C")
    nota2 = ""
    if RS[2026]["tem2"] and C26 is not None and not C26[C26.turno == "2º turno"].dj.any():
        nota2 = ' <p class="nota">Nenhuma ação do 2º turno de 2026 estava no DataJud na consulta de 29/11/2026; liminares e resultados desse turno ficam em aberto.</p>'
    t26 = "com 2º turno em 25/10/2026" if RS[2026]["tem2"] else "decidida no 1º turno, em 04/10/2026"
    H = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Contencioso governo {uf}</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,500;8..60,600&family=Source+Sans+3:wght@400;600&family=IBM+Plex+Mono:wght@500&display=swap">
<style>
{CSS}
</style>
</head>
<body>
<main>
<div class="aviso">Página interna, não publicada. Versão com dados finais: Portal de Dados Abertos do TSE (grupo Processual), carga de 28/11/2026 para 2018, 2022 e 2026; candidatos, vices e coligações pelo cadastro de candidatos do TSE; liminares e resultados pelo DataJud/CNJ, consulta de 29/11/2026. A versão anterior usava a carga de 17/10/2026 e não tinha o fim do 2º turno.</div>
<header>
<h1>Contencioso de propaganda na disputa pelo governo {NOMES[uf]} (2018, 2022 e 2026)</h1>
<p class="sub">Como as campanhas ao governo usam o TRE-{uf}: quem processa mais, quem ganha mais, o efeito do 2º turno e a velocidade das decisões. Eleição de 2026 {t26}.</p>
</header>
<section class="sintese">
<h2>Síntese</h2>
<ul>{''.join(f'<li>{x}</li>' for x in li)}</ul>
<p class="nota">Síntese gerada a partir das tabelas abaixo. Par principal por eleição: {'; '.join(pares)}.</p>
</section>
{extra}
<section>
<h2>1. Quem processa mais</h2>
<p>Todas as campanhas ao governo, como autoras e como rés, nas ações originárias do TRE-{uf} (representação, direito de resposta, notícia de irregularidade em propaganda, AIJE e tutela cautelar antecedente) de 20/07 ao dia da eleição; havendo 2º turno, até ele. “Contra rivais” e “de rivais” contam só as ações em que o outro polo é outra campanha ao governo. Campanhas com menos de 3 ações ficam de fora. As notícias de irregularidade em propaganda, em geral enviadas por eleitores (inclusive pelo aplicativo Pardal), não têm campanha autora: entram só nas ações sofridas.</p>
{tab(["Ano","Campanha","Ações movidas","contra rivais","Ações sofridas","de rivais","do Ministério Público"], S1)}
</section>
<section>
<h2>2. Quem ganha mais</h2>
<p>Resultado em 1ª instância registrado no DataJud. “Venceu” soma procedência e procedência em parte; “perdeu” soma improcedência e não provimento; “sem mérito” é perda do objeto. A taxa de vitória considera só as ações com mérito julgado. Do lado da ré, “condenada” é a ação julgada procedente contra ela. Ações localizadas no DataJud: {cob}.</p>
{tab(["Ano","Campanha","Movidas","Venceu","Perdeu","Sem mérito","Sem resultado","Taxa de vitória","Liminar concedida","Sofridas","Condenada","Absolvida","Taxa de condenação"], S2)}
</section>
<section>
<h2>3. O 2º turno aumenta a judicialização?</h2>
{('<p>Ações movidas por campanhas ao governo, por dia, em cada turno (sem as notícias de irregularidade). O 1º turno conta de 20/07 ao dia da eleição; o 2º, do dia seguinte até o dia do 2º turno.</p>' + tab(["Ano","Campanha autora","1º turno","por dia","2º turno","por dia","Aumento"], S3)) if S3 else '<p>Não houve 2º turno para governador em nenhuma das três eleições.</p>'}
</section>
<section>
<h2>4. Velocidade entre as duas principais campanhas</h2>
<p>Par principal: os dois finalistas, quando houve 2º turno; sem 2º turno, o eleito e a campanha que mais litigou com ele. Prazo: da autuação à primeira decisão, sentença ou acórdão; três dias aproximam as 72 horas do art. 58, § 2º, da Lei 9.504/1997. Com 2º turno, as linhas se separam por turno.</p>
{tab(["Eleição","Ações de → contra","Ações","Em até 3 dias","Em até 10 dias","Mediana (dias)","Sem decisão","Fisher, 3 dias (p)"], S4)}
</section>
<section>
<h2>5. Liminares entre as duas principais campanhas</h2>
<p>Pelos andamentos do DataJud (códigos TPU 339 e 892 para liminar concedida, 792 para não concedida). Percentuais sobre as ações localizadas no DataJud.</p>
{tab(["Eleição","Ações de → contra","Ações","No DataJud","Liminar apreciada","Liminar concedida","Fisher, concedida (p)"], S5) if S5 else '<p>Sem ações do par principal localizadas no DataJud.</p>'}{nota2}
</section>
<section>
<h2>6. Juízes auxiliares em 2026</h2>
<p>Ações entre as duas principais campanhas por juiz: autor da primeira decisão monocrática registrada; sem decisão, o relator atual.</p>
{tab(["Juiz","Campanha autora","Campanha autora"], S6)}
</section>
<section>
<h2>7. As {len(lista)} ações de 2026 entre as duas principais campanhas</h2>
<p>Para conferência no PJe. O número do processo abre a consulta pública.</p>
{tab(["Processo","Classe","Autuação","Turno","Autor","Juiz","Dias até a 1ª decisão","Liminar apreciada","Resultado"], lista, "tab lista")}
</section>
<section>
<h2>Método</h2>
<ul class="fontes">
<li><b>Identificação automática das campanhas.</b> Para cada candidato a governador, a rotina lê no cadastro de candidatos do TSE o nome do titular e do vice, a coligação e o partido, e procura nas partes dos processos (só as da fase no TRE, sem advogados nem fiscal da lei): nome do titular ou do vice, CNPJ de campanha (“ELEICAO ano NOME GOVERNADOR”), nome da coligação e diretório estadual do partido. Uma ação só entra se envolver ao menos um titular, vice, coligação ou CNPJ de campanha ao governo, para não contar disputas de deputados entre os mesmos partidos. Nomes genéricos de coligação (“Federação”, “Partido isolado”) são ignorados.</li>
<li><b>Validação.</b> Aplicada ao Rio de Janeiro, a rotina reproduz as contagens da página do RJ montada à mão: 107 ações de Ruas e 45 de Paes em 2026; 56 de Castro e 17 de Freixo em 2022; 50 de Paes e 46 de Witzel em 2018.</li>
<li><b>Limites.</b> Coligações que valem para governo e Senado levam para a conta do governo as ações sobre o Senado. Partidos em federação sem coligação própria só são identificados pelo nome do candidato. A cobertura do DataJud varia por ano e por tribunal (seção 2); o DataJud registra liminar e sentença, não o teor da decisão. Os números são descritivos e não dizem nada sobre a intenção dos julgadores.</li>
<li><b>Normas.</b> Lei 9.504/1997, arts. 2º, § 1º, 8º, 58, § 2º, e 96, II, §§ 3º e 4º; Res.-TSE 23.608/2019, art. 2º; CF, arts. 28 e 77.</li>
<li><b>Fontes.</b> <a href="https://dadosabertos.tse.jus.br/dataset/?groups=processual">Portal de Dados Abertos do TSE, grupo Processual</a>; <a href="https://dadosabertos.tse.jus.br/dataset/?groups=candidatos">cadastro de candidatos</a>; <a href="https://datajud-wiki.cnj.jus.br/api-publica/">API pública do DataJud/CNJ</a>.</li>
</ul>
</section>
</main>
</body>
</html>"""
    return H, RS

if __name__ == "__main__":
    import json
    for uf in sys.argv[1:]:
        extra = open(f"analise/governos/extra_{uf}.html").read() if __import__("os").path.exists(f"analise/governos/extra_{uf}.html") else ""
        H, RS = pagina(uf, extra)
        open(f"analise/governos/{uf}.html", "w").write(H)
        print(uf, {a: (len(R["C"]), R.get("par")) for a, R in RS.items()})
