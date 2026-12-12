"""Funções comuns da coleta de financiamento de campanha (TSE e DataJud).

Só biblioteca padrão + pandas. Tudo é tolerante a falhas: cada etapa grava o que
conseguiu e registra o erro em dados/financiamento/log.json, para que a próxima
rodada seja ajustada sem perder o resto.
"""
import json, os, re, time, unicodedata, urllib.request, urllib.error

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
SAIDA = os.path.join(RAIZ, "dados", "financiamento")
TMP = os.environ.get("FIN_TMP", "/tmp/financiamento")
os.makedirs(SAIDA, exist_ok=True)
os.makedirs(TMP, exist_ok=True)
UA = {"User-Agent": "Monitoramento-TSE-BR (pesquisa academica; financiamento de campanha)"}
_LOG = os.path.join(SAIDA, "log.json")


def log(etapa, **info):
    try:
        with open(_LOG, encoding="utf-8") as f:
            dados = json.load(f)
    except Exception:
        dados = {}
    dados.setdefault(etapa, []).append({"quando": time.strftime("%Y-%m-%d %H:%M:%S"), **info})
    with open(_LOG, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1, default=str)
    print(etapa, json.dumps(info, ensure_ascii=False, default=str)[:600], flush=True)


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def get_json(url, tentativas=4, dados=None, cabecalhos=None, timeout=120):
    espera = 5
    for t in range(tentativas):
        try:
            req = urllib.request.Request(url, data=dados, headers={**UA, **(cabecalhos or {})},
                                         method="POST" if dados else "GET")
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            corpo = e.read().decode("utf-8", "ignore")[:800]
            if e.code < 500 or t == tentativas - 1:
                raise RuntimeError(f"HTTP {e.code}: {corpo}")
        except Exception:
            if t == tentativas - 1:
                raise
        time.sleep(espera); espera *= 2


def baixar_arquivo(url, destino, tentativas=4):
    """Baixa em streaming para o disco (os zips de prestação de contas passam de 1 GB)."""
    if os.path.exists(destino) and os.path.getsize(destino) > 0:
        return destino
    espera = 10
    for t in range(tentativas):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=600) as r, open(destino + ".part", "wb") as f:
                while True:
                    bloco = r.read(1 << 22)
                    if not bloco:
                        break
                    f.write(bloco)
            os.replace(destino + ".part", destino)
            return destino
        except Exception:
            if t == tentativas - 1:
                raise
            time.sleep(espera); espera *= 2


def existe(url):
    try:
        req = urllib.request.Request(url, headers=UA, method="HEAD")
        with urllib.request.urlopen(req, timeout=60) as r:
            return {"ok": True, "tamanho": r.headers.get("Content-Length"), "modificado": r.headers.get("Last-Modified")}
    except Exception as e:
        return {"ok": False, "erro": str(e)[:200]}
