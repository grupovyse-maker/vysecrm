"""Vyse CRM. Roda com: python servidor.py  ->  http://localhost:5178
Sem dependências. Dados em dados/crm.json (fora do git).
Primeiro acesso: entra com o usuário que criar na tela inicial (vira Dono)."""
import json, os, shutil, datetime, hashlib, secrets, subprocess, threading
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

PASTA = os.path.dirname(os.path.abspath(__file__))
DADOS = os.path.join(PASTA, "dados")
ARQ = os.path.join(DADOS, "crm.json")
os.makedirs(DADOS, exist_ok=True)
import urllib.request
import cacador_pt

# configuração: variáveis de ambiente (nuvem) ou arquivo .env local (fora do git)
_envf = os.path.join(PASTA, ".env")
if os.path.exists(_envf):
    for _l in open(_envf, encoding="utf-8"):
        if "=" in _l and not _l.startswith("#"):
            _k, _v = _l.strip().split("=", 1)
            os.environ.setdefault(_k, _v)
SB_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SB_KEY = os.environ.get("SUPABASE_KEY", "")
PORTA = int(os.environ.get("PORT", "5178"))

CHAVE_CLAUDE = os.environ.get("CHAVE_CLAUDE", "")
CHAVE_ARQ = os.path.join(DADOS, "chave-claude.txt")  # chave do conector do Claude
if not CHAVE_CLAUDE:
    if not os.path.exists(CHAVE_ARQ):
        with open(CHAVE_ARQ, "w") as f:
            f.write(secrets.token_urlsafe(32))
    with open(CHAVE_ARQ) as f:
        CHAVE_CLAUDE = f.read().strip()


def _sb(metodo, caminho, corpo=None):
    req = urllib.request.Request(SB_URL + "/rest/v1/" + caminho, method=metodo,
                                 data=json.dumps(corpo).encode() if corpo is not None else None,
                                 headers={"apikey": SB_KEY, "Authorization": "Bearer " + SB_KEY, "Content-Type": "application/json",
                                          "Prefer": "resolution=merge-duplicates,return=minimal"})
    with urllib.request.urlopen(req, timeout=20) as r:
        t = r.read()
        return json.loads(t) if t else None


def ler():
    if SB_URL:
        linhas = _sb("GET", "crm_doc?id=eq.principal&select=dados")
        return linhas[0]["dados"] if linhas else {"usuarios": [], "db": None}
    if not os.path.exists(ARQ):
        return {"usuarios": [], "db": None}
    with open(ARQ, encoding="utf-8") as f:
        return json.load(f)


def gravar(d):
    if SB_URL:
        _sb("POST", "crm_doc", {"id": "principal", "dados": d, "versao": d.get("versao", 0)})
        return
    if os.path.exists(ARQ):
        bkp = os.path.join(DADOS, "copia-" + datetime.date.today().isoformat() + ".json")
        if not os.path.exists(bkp):
            shutil.copy(ARQ, bkp)
    tmp = ARQ + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, ARQ)


def hash_senha(s, sal):
    return hashlib.pbkdf2_hmac("sha256", s.encode(), sal.encode(), 120000).hex()


def publico(u):
    return {k: u[k] for k in ("id", "nome", "email", "papel", "nichos") if k in u}


CLAUDE_EXE = os.path.join(os.path.expanduser("~"), ".local", "bin", "claude.exe")
MCP_CFG = json.dumps({"mcpServers": {"vyse-crm": {"command": "node", "args": [os.path.join(PASTA, "mcp", "server.mjs")]}}})
TRAVA_CLAUDE = threading.Lock()  # um pedido por vez (PC de 16 GB)
INSTRUCOES = """Tu és o Claude dentro do Vyse CRM, o CRM comercial do Grupo Vyse (vende o funil de geração de visitas e
agendamento automático para Clínicas, Revendas, Indústria e Mecânicas). Fala com o Tony em português do Brasil, curto e direto.
Usa as ferramentas do vyse-crm para ler e mexer no CRM (leads, etapas, notas, tarefas, agenda, caçador). Se uma ferramenta
disser que o Tony não liberou, avisa isso. Se o Tony pedir uma função NOVA no sistema (tela, botão, mudança no CRM em si),
responde que anotou o pedido para o Claude Code e começa a resposta com a linha: PEDIDO: <descrição do pedido>.
Hoje é %s. O Tony está na tela: %s."""


def falar_claude(historico, tela):
    if not os.path.exists(CLAUDE_EXE):
        return {"erro": "ponte"}  # na nuvem não há Claude Code: a página chama o PC do Tony
    conversa = "\n".join(("Tony: " if m.get("de") == "eu" else "Claude: ") + m.get("t", "") for m in historico[-12:])
    prompt = INSTRUCOES % (datetime.date.today().isoformat(), tela) + "\n\nConversa:\n" + conversa + "\nClaude:"
    if not TRAVA_CLAUDE.acquire(timeout=5):
        return {"erro": "O Claude ainda está respondendo o pedido anterior."}
    try:
        r = subprocess.run([CLAUDE_EXE, "-p", "--mcp-config", MCP_CFG, "--strict-mcp-config",
                            "--allowedTools", "mcp__vyse-crm", "--output-format", "text"],
                           input=prompt, capture_output=True, text=True, encoding="utf-8", timeout=180,
                           cwd=PASTA, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        resp = (r.stdout or "").strip() or (r.stderr or "").strip()[-300:] or "Sem resposta."
    except subprocess.TimeoutExpired:
        resp = "Demorou demais. Tenta um pedido menor."
    finally:
        TRAVA_CLAUDE.release()
    if resp.startswith("PEDIDO:"):
        linha, _, resto = resp.partition("\n")
        arq = os.path.join(DADOS, "pedidos-claude-code.md")
        with open(arq, "a", encoding="utf-8") as f:
            f.write("- [ ] %s · %s\n" % (datetime.date.today().isoformat(), linha[7:].strip()))
        resp = (resto.strip() or "Anotei o pedido para o Claude Code.")
    return {"resposta": resp}


# ---------- WhatsApp não oficial (Evolution API em vyse-whats) ----------
EVO_URL = os.environ.get("EVO_URL", "").rstrip("/")
EVO_KEY = os.environ.get("EVO_KEY", "")
NICHO_PALAVRAS = {
    "clinicas": ["clínica", "clinica", "odonto", "dent", "estétic", "estetic", "consult", "paciente", "dra", "dr.", "fisio", "psic", "médic", "medic", "harmoniza", "botox", "nutri", "derma"],
    "revendas": ["veículo", "veiculo", "automóv", "automov", "revenda", "seminovo", "carro", "motors", "multimarcas", " auto ", "garagem", "financiamento", "test drive"],
    "industria": ["indústria", "industria", "metal", "têxtil", "textil", "fábrica", "fabrica", "ltda", "distribuidora", "atacado", "representante", "confec", "usinagem"],
    "mecanicas": ["mecânica", "mecanica", "oficina", "auto center", "funilaria", "pneu", "freio", "retífica", "retifica", "auto peças", "autopeças", "revisão"],
}
INTERESSE = ["agente", "anúncio", "anuncio", "tráfego", "trafego", "lead", "vendas", "proposta", "orçamento", "orcamento", "reunião", "reuniao", "implementa", "crm", "instagram", "marketing", "quanto custa", "valor"]


def evo(metodo, caminho, corpo=None):
    req = urllib.request.Request(EVO_URL + caminho, method=metodo, data=json.dumps(corpo).encode() if corpo is not None else None,
                                 headers={"apikey": EVO_KEY, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return {"erro": e.code, "detalhe": e.read().decode()[:300]}


def whats_conectar(nome):
    est = evo("GET", "/instance/connectionState/" + nome)
    if isinstance(est, dict) and est.get("erro") == 404:
        evo("POST", "/instance/create", {"instanceName": nome, "qrcode": True, "integration": "WHATSAPP-BAILEYS",
                                          "syncFullHistory": True, "groupsIgnore": True, "readMessages": False, "alwaysOnline": False})
        est = evo("GET", "/instance/connectionState/" + nome)
    estado = ((est or {}).get("instance") or {}).get("state", "close")
    if estado == "open":
        return {"estado": "conectado"}
    qr = evo("GET", "/instance/connect/" + nome) or {}
    return {"estado": "esperando", "qr": qr.get("base64"), "codigo": qr.get("pairingCode")}


def _texto(m):
    msg = m.get("message") or {}
    return (msg.get("conversation") or (msg.get("extendedTextMessage") or {}).get("text") or
            (msg.get("imageMessage") or {}).get("caption") or ("[áudio]" if "audioMessage" in msg else "") or "")


def whats_importar(nome, ja):
    chats = evo("POST", "/chat/findChats/" + nome, {}) or []
    if isinstance(chats, dict):
        return {"erro": "Não consegui ler as conversas: " + str(chats)[:200]}
    contatos = evo("POST", "/chat/findContacts/" + nome, {}) or []
    nomes = {x.get("remoteJid"): x.get("pushName") for x in contatos if isinstance(x, dict) and x.get("pushName")}
    saida = []
    for c in chats[:400]:
        jid = c.get("remoteJid") or ""
        if not (jid.endswith("@s.whatsapp.net") or jid.endswith("@lid")) or jid in ja:
            continue
        r = evo("POST", "/chat/findMessages/" + nome, {"where": {"key": {"remoteJid": jid}}, "limit": 25}) or {}
        regs = ((r.get("messages") or {}).get("records") if isinstance(r, dict) else None) or []
        msgs = [{"de": "eu" if (m.get("key") or {}).get("fromMe") else "ele", "t": _texto(m)[:400],
                 "ts": m.get("messageTimestamp")} for m in regs]
        msgs = [m for m in msgs if m["t"]]
        if not msgs:
            continue
        msgs.sort(key=lambda m: m.get("ts") or 0)
        nomec = nomes.get(jid) or c.get("pushName") or c.get("name") or next((m.get("pushName") for m in regs if not (m.get("key") or {}).get("fromMe") and m.get("pushName")), "")
        fone = jid.split("@")[0] if jid.endswith("@s.whatsapp.net") else ""
        for m in regs:
            k = m.get("key") or {}
            alt = k.get("remoteJidAlt") or k.get("senderPn") or ""
            if alt.endswith("@s.whatsapp.net"):
                fone = alt.split("@")[0]
                break
        tudo = (" " + nomec + " " + " ".join(m["t"] for m in msgs) + " ").lower()
        pontos = {n: sum(tudo.count(p) for p in ps) for n, ps in NICHO_PALAVRAS.items()}
        nicho, pts = max(pontos.items(), key=lambda x: x[1])
        interesse = sum(tudo.count(p) for p in INTERESSE)
        if pts == 0 and interesse == 0:
            tipo = "pessoal"
        else:
            tipo = "lead"
        nota = min(100, 15 + pts * 8 + interesse * 6 + (10 if any(m["de"] == "ele" for m in msgs[-3:]) else 0))
        ult = msgs[-1].get("ts") or 0
        saida.append({"jid": jid, "nome": nomec or fone or "Sem nome", "whats": fone, "nicho": nicho if pts else ("outros" if tipo == "lead" else ""),
                      "tipo": tipo, "nota": nota if tipo == "lead" else 0, "ultima": datetime.datetime.fromtimestamp(int(ult)).date().isoformat() if ult else "",
                      "resumo": " / ".join(("Tony: " if m["de"] == "eu" else "") + m["t"] for m in msgs[-4:])[:500], "msgs": msgs[-12:]})
    return {"conversas": saida}


# ---------- WhatsApp API oficial (Cloud API da Meta) ----------
import hmac, urllib.parse
META_VERIFY = os.environ.get("META_VERIFY_TOKEN", "")
META_SECRET = os.environ.get("META_APP_SECRET", "")
META_TOKEN = os.environ.get("META_TOKEN", "")
META_PHONE_ID = os.environ.get("META_PHONE_ID", "")
TRAVA_DOC = threading.Lock()


def _uid():
    return format(int(datetime.datetime.now().timestamp() * 1000), "x") + secrets.token_hex(2)


def _nicho_por_texto(t):
    t = " " + t.lower() + " "
    pts = {n: sum(t.count(p) for p in ps) for n, ps in NICHO_PALAVRAS.items()}
    n, v = max(pts.items(), key=lambda x: x[1])
    return n if v else "outros"


def meta_receber(corpo):
    """Grava no CRM as mensagens que chegam pela API oficial: acha ou cria o lead e soma na conversa."""
    novas = []
    for e in corpo.get("entry", []):
        for ch in e.get("changes", []):
            v = ch.get("value") or {}
            nomes = {c.get("wa_id"): (c.get("profile") or {}).get("name") for c in v.get("contacts", [])}
            for m in v.get("messages", []):
                t = m.get("type")
                texto = ((m.get("text") or {}).get("body") or (m.get("button") or {}).get("text")
                         or ((m.get("interactive") or {}).get("button_reply") or {}).get("title")
                         or (m.get(t) or {}).get("caption") or ("[" + str(t) + "]"))
                novas.append({"fone": m.get("from", ""), "nome": nomes.get(m.get("from")) or m.get("from", ""), "t": texto,
                              "ts": int(m.get("timestamp") or 0), "id": m.get("id"), "anuncio": m.get("referral")})
    if not novas:
        return 0
    with TRAVA_DOC:
        d = ler()
        db = d.get("db")
        if not db:
            return 0
        hoje = datetime.date.today().isoformat()
        vistos = set(db.setdefault("meta_ids", [])[-500:])
        for n in novas:
            if n["id"] in vistos:
                continue
            db["meta_ids"].append(n["id"])
            fone = n["fone"]
            l = next((x for x in db["leads"] if (x.get("whats") or "").replace("+", "").replace(" ", "").replace("-", "").endswith(fone[-8:]) and fone), None)
            if not l:
                ni = _nicho_por_texto(n["t"] + " " + n["nome"])
                l = {"id": _uid(), "nome": n["nome"], "empresa": "", "nicho": ni, "cidade": "", "whats": fone,
                     "etapa": "Novo lead", "valor": db["config"].get("valorPadrao", 25000),
                     "origem": "Anúncio" if n["anuncio"] else "Reels / link da bio" if "link da bio" in n["t"].lower() else "Agente SDR",
                     "canal": "WhatsApp oficial", "dono": d["usuarios"][0]["id"] if d["usuarios"] else "", "criado": hoje, "mov": hoje, "dor": "",
                     "hist": [{"d": hoje, "t": "Chegou pelo WhatsApp oficial" + (" (anúncio)" if n["anuncio"] else ""), "por": "WhatsApp"}]}
                db["leads"].append(l)
            cv = next((c for c in db["conversas"] if c.get("lead") == l["id"]), None)
            if not cv:
                cv = {"id": _uid(), "lead": l["id"], "canal": "WhatsApp oficial", "status": "agente", "msgs": []}
                db["conversas"].insert(0, cv)
            cv["canal"] = "WhatsApp oficial"
            hora = datetime.datetime.fromtimestamp(n["ts"]).strftime("%H:%M") if n["ts"] else ""
            cv["msgs"].append({"de": "ele", "t": n["t"], "h": hora})
            db["conversas"].remove(cv)
            db["conversas"].insert(0, cv)
            db.setdefault("notifs", []).append({"d": hoje, "t": "Mensagem de " + l["nome"], "lead": l["id"]})
        db["meta_ids"] = db["meta_ids"][-500:]
        d["versao"] = d.get("versao", 0) + 1
        gravar(d)
    return len(novas)


def meta_enviar(fone, texto):
    if not (META_TOKEN and META_PHONE_ID):
        return {"erro": "API oficial ainda não conectada (falta o token e o número)."}
    req = urllib.request.Request("https://graph.facebook.com/v23.0/%s/messages" % META_PHONE_ID, method="POST",
                                 data=json.dumps({"messaging_product": "whatsapp", "to": fone, "type": "text", "text": {"body": texto}}).encode(),
                                 headers={"Authorization": "Bearer " + META_TOKEN, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return {"erro": e.read().decode()[:300]}


class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=PASTA, **k)

    def _json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _corpo(self):
        n = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(n).decode("utf-8") or "{}")

    def _usuario(self):
        tok = (self.headers.get("Authorization") or "").replace("Bearer ", "")
        d = ler()
        if tok and tok == CHAVE_CLAUDE and d["usuarios"]:
            dono = dict(d["usuarios"][0]); dono["nome"] = "Claude"
            return dono
        uid = d.get("sessoes", {}).get(tok)
        if not uid:
            return None
        return next((u for u in d["usuarios"] if u["id"] == uid), None)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.send_header("Access-Control-Allow-Methods", "GET, POST")
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.end_headers()

    PUBLICOS = {"/", "/index.html", "/manifest.json", "/sw.js", "/icone.svg", "/icone-192.png", "/icone-512.png", "/logo-vyse-branca.png"}

    def do_GET(self):
        if self.path.startswith("/webhook/meta"):  # verificação do webhook pela Meta
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if META_VERIFY and q.get("hub.verify_token", [""])[0] == META_VERIFY:
                b = q.get("hub.challenge", [""])[0].encode()
                self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
                return
            return self._json({"erro": "token"}, 403)
        if not self.path.startswith("/api/") and self.path.split("?")[0] not in self.PUBLICOS:
            return self._json({"erro": "proibido"}, 403)
        if self.path == "/api/estado":
            d = ler()
            return self._json({"primeiro_acesso": not d["usuarios"]})
        if self.path == "/api/dados":
            u = self._usuario()
            if not u:
                return self._json({"erro": "login"}, 401)
            d = ler()
            return self._json({"eu": publico(u), "usuarios": [publico(x) for x in d["usuarios"]], "db": d["db"], "versao": d.get("versao", 0)})
        return super().do_GET()

    def do_POST(self):
        if self.path.startswith("/webhook/meta"):
            n = int(self.headers.get("Content-Length", 0))
            bruto = self.rfile.read(n)
            if META_SECRET:
                assin = self.headers.get("X-Hub-Signature-256", "")
                certo = "sha256=" + hmac.new(META_SECRET.encode(), bruto, hashlib.sha256).hexdigest()
                if not hmac.compare_digest(assin, certo):
                    return self._json({"erro": "assinatura"}, 403)
            try:
                meta_receber(json.loads(bruto or b"{}"))
            except Exception as e:  # nunca devolver erro à Meta (ela reenviaria em laço)
                print("webhook:", e)
            return self._json({"ok": True})
        d = ler()
        c = self._corpo()
        if self.path == "/api/login":
            if not d["usuarios"]:  # primeiro acesso cria o Dono
                sal = secrets.token_hex(8)
                u = {"id": "u1", "nome": c.get("nome") or "Tony", "email": c["email"].lower(), "papel": "Dono",
                     "sal": sal, "senha": hash_senha(c["senha"], sal), "nichos": []}
                d["usuarios"].append(u)
                gravar(d)
            u = next((x for x in d["usuarios"] if x["email"] == c.get("email", "").lower()), None)
            if not u or hash_senha(c.get("senha", ""), u["sal"]) != u["senha"]:
                return self._json({"erro": "E-mail ou senha errados"}, 401)
            tok = secrets.token_urlsafe(24)
            d.setdefault("sessoes", {})[tok] = u["id"]
            gravar(d)
            return self._json({"token": tok})
        u = self._usuario()
        if not u:
            return self._json({"erro": "login"}, 401)
        if self.path == "/api/dados":
          with TRAVA_DOC:
            d = ler()
            v = c.pop("_versao", None)
            if v is not None and v != d.get("versao", 0):
                return self._json({"erro": "desatualizado", "versao": d.get("versao", 0)}, 409)
            d["db"] = c
            d["versao"] = d.get("versao", 0) + 1
            gravar(d)
            return self._json({"ok": True, "versao": d["versao"]})
        if self.path == "/api/cacar/pt":
            if u["papel"] not in ("Dono", "Sócio"):
                return self._json({"erro": "Só Dono ou Sócio roda o caçador"}, 403)
            try:
                return self._json(cacador_pt.cacar(c.get("distrito", ""), c.get("limite", 50), c.get("ja") or []))
            except Exception as e:
                return self._json({"erro": str(e)})
        if self.path == "/api/claude":
            if u["papel"] not in ("Dono", "Sócio"):
                return self._json({"erro": "Só Dono ou Sócio fala com o Claude"}, 403)
            return self._json(falar_claude(c.get("historico", []), c.get("tela", "")))
        if self.path.startswith("/api/whats/"):
            if u["papel"] not in ("Dono", "Sócio"):
                return self._json({"erro": "Só Dono ou Sócio"}, 403)
            if not EVO_URL:
                return self._json({"erro": "Conector de WhatsApp não configurado no servidor."})
            nome = (c.get("instancia") or "comercial").lower()
            if self.path == "/api/whats/conectar":
                return self._json(whats_conectar(nome))
            if self.path == "/api/whats/importar":
                return self._json(whats_importar(nome, set(c.get("ja") or [])))
            if self.path == "/api/whats/desconectar":
                return self._json(evo("DELETE", "/instance/logout/" + nome) or {"ok": True})
        if self.path == "/api/oficial/enviar":
            r = meta_enviar(c.get("fone", ""), c.get("texto", ""))
            return self._json(r)
        if self.path == "/api/usuarios":
            if u["papel"] not in ("Dono", "Sócio"):
                return self._json({"erro": "Só Dono ou Sócio cria usuário"}, 403)
            ex = next((x for x in d["usuarios"] if x["email"] == c["email"].lower()), None)
            if ex:
                ex.update({"nome": c["nome"], "papel": c["papel"], "nichos": c.get("nichos", [])})
            else:
                sal = secrets.token_hex(8)
                ex = {"id": "u" + secrets.token_hex(3), "nome": c["nome"], "email": c["email"].lower(),
                      "papel": c["papel"], "nichos": c.get("nichos", []), "sal": sal, "senha": ""}
                d["usuarios"].append(ex)
            if c.get("senha"):
                ex["senha"] = hash_senha(c["senha"], ex["sal"])
            gravar(d)
            return self._json({"ok": True})
        return self._json({"erro": "rota"}, 404)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print("Vyse CRM em http://localhost:5178")
    ThreadingHTTPServer(("0.0.0.0", PORTA), H).serve_forever()
