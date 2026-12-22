"""Caçador de Portugal: stands de automóveis por distrito.
Fonte: cópia do OpenStreetMap (grátis, sem chave). Também lê o site do próprio stand.
Não envia nada a ninguém: só devolve achados para a fila de aprovação."""
import ipaddress, json, os, re, socket, unicodedata, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

DISTRITOS = {"01": "Aveiro", "02": "Beja", "03": "Braga", "04": "Bragança", "05": "Castelo Branco", "06": "Coimbra",
             "07": "Évora", "08": "Faro", "09": "Guarda", "10": "Leiria", "11": "Lisboa", "12": "Portalegre",
             "13": "Porto", "14": "Santarém", "15": "Setúbal", "16": "Viana do Castelo", "17": "Vila Real",
             "18": "Viseu", "20": "Açores", "30": "Madeira"}
MAPA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mapa_pt.json")
AGENTE = "vyse-crm-prospeccao/1.0"
MAX_SITES = 120  # por rodada, para a resposta não estourar o tempo


def telefone(bruto):
    """Número português em +351XXXXXXXXX, ou '' se não for um."""
    n = re.sub(r"\D", "", bruto or "")
    if n.startswith("00"):
        n = n[2:]
    if len(n) == 12 and n.startswith("351"):
        n = n[3:]
    return "+351" + n if len(n) == 9 and n[0] in "29" else ""


def movel(n):
    return n.startswith("+3519")


def chave(texto):
    t = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", t)


def _publico(url):
    """Só http(s) para endereço público: o site vem de um mapa aberto, que qualquer um edita."""
    p = urllib.parse.urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        return False
    try:
        ips = {i[4][0] for i in socket.getaddrinfo(p.hostname, None)}
    except (OSError, UnicodeError):
        return False
    return all(ipaddress.ip_address(ip.split("%")[0]).is_global for ip in ips)


class _Redireciona(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _publico(newurl):
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_abridor = urllib.request.build_opener(_Redireciona)


def _abrir(url):
    try:
        if not _publico(url):
            return ""
        req = urllib.request.Request(url, headers={"User-Agent": AGENTE})
        with _abridor.open(req, timeout=7) as r:
            return r.read(600_000).decode("utf-8", "ignore")
    except Exception:  # site fora do ar, certificado vencido etc.: segue sem ele
        return ""


def pagina_de_contacto(html, url):
    """Link "contacto" do próprio site, ou ''."""
    for m in re.finditer(r"""href=["']([^"'#]*contac?t[^"'#]*)["']""", html, re.I):
        destino = urllib.parse.urljoin(url, m.group(1))
        if (urllib.parse.urlparse(destino).hostname == urllib.parse.urlparse(url).hostname
                and not re.search(r"\.(css|js|png|jpe?g|svg|pdf|woff2?)(\?|$)", destino, re.I)):
            return destino
    return ""


def ler_site(url, abrir=_abrir):
    """Devolve (whatsapp, telemovel, fixo, email) da página inicial e, se faltar, da de contactos."""
    if not url.startswith("http"):
        url = "https://" + url
    html = abrir(url)
    achado = extrair(html)
    outra = "" if achado[0] or achado[1] else pagina_de_contacto(html, url)
    if outra:
        achado = tuple(a or b for a, b in zip(achado, extrair(abrir(outra))))
    return achado


def extrair(html):
    zap = ""
    for m in re.finditer(r"(?:wa\.me/|whatsapp\.com/send/?\?(?:[^\"'<> ]*?&(?:amp;)?)?phone=)(?:%2B|\+)?([\d]{9,14})", html):
        zap = telefone(m.group(1))
        if zap:
            break
    nums = [telefone(x) for x in re.findall(r"tel:([+\d\s().-]{9,20})", html)]
    nums += [telefone(x) for x in re.findall(r"(?<![\d/=_.-])(?:\+351[\s.]?)?9[1236]\d[\s.]?\d{3}[\s.]?\d{3}(?![\d_-])", html)]
    nums = [n for n in nums if n]
    email = re.search(r"mailto:([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})", html)
    return (zap, next((n for n in nums if movel(n)), ""), next((n for n in nums if not movel(n)), ""),
            email.group(1) if email else "")


def consultar_mapa(distrito):
    """Lê a cópia do mapa guardada no CRM (atualizar com gerar_mapa_pt.py)."""
    with open(MAPA, encoding="utf-8") as f:
        return json.load(f)["distritos"].get(distrito, [])


def _tag(t, *nomes):
    return next((t[n].split(";")[0].strip() for n in nomes if t.get(n)), "")


def cacar(distrito, limite=50, ja=(), so_movel=False, mapa=consultar_mapa, site=ler_site):
    if distrito not in DISTRITOS:
        return {"erro": "Escolha um distrito."}
    limite = max(1, min(int(limite or 50), 200))
    vistos = {chave(x) for x in ja if x}
    vistos |= {chave(telefone(x)) for x in ja if telefone(x)}
    brutos = []
    for t in mapa(distrito):
        nome = _tag(t, "name", "brand", "operator")
        if not nome:
            continue
        nums = [n for n in (telefone(_tag(t, k)) for k in ("contact:whatsapp", "contact:mobile", "mobile", "contact:phone", "phone")) if n]
        brutos.append({"nome": nome, "cidade": _tag(t, "addr:city") or DISTRITOS[distrito],
                       "zap": telefone(_tag(t, "contact:whatsapp")), "movel": next((n for n in nums if movel(n)), ""),
                       "fixo": next((n for n in nums if not movel(n)), ""), "email": _tag(t, "contact:email", "email"),
                       "site": _tag(t, "website", "contact:website")})
    total = len(brutos)
    brutos = [b for b in brutos if chave(b["nome"] + b["cidade"]) not in vistos
              and not any(n and chave(n) in vistos for n in (b["zap"], b["movel"], b["fixo"]))]
    abrir = [b for b in brutos if b["site"] and not b["zap"]][:MAX_SITES]
    with ThreadPoolExecutor(8) as ex:
        for b, (zap, mv, fixo, email) in zip(abrir, ex.map(lambda x: site(x["site"]), abrir)):
            b["zap"], b["movel"] = zap, b["movel"] or mv
            b["fixo"], b["email"] = b["fixo"] or fixo, b["email"] or email
    achados, usados = [], set()
    for b in brutos:
        contato = b["zap"] or b["movel"] or ("" if so_movel else b["fixo"] or b["email"])
        if not contato or contato in usados or chave(contato) in vistos:
            continue
        usados.add(contato)
        if b["zap"]:
            nota, sinal = 80, "Tem WhatsApp no site"
        elif b["movel"]:
            nota, sinal = 65, "Telemóvel publicado (confirmar WhatsApp)"
        else:
            nota, sinal = 40, "Só fixo ou e-mail"
        if b["site"]:
            sinal += " · " + b["site"]
        fone = b["zap"] or b["movel"] or b["fixo"]
        if b["email"] and not (b["zap"] or b["movel"]):
            sinal += " · e-mail: " + b["email"]
        achados.append({"empresa": b["nome"], "cidade": b["cidade"] + " (Portugal)", "whats": fone,
                        "nota": nota, "sinal": sinal, "email": b["email"]})
    achados.sort(key=lambda a: -a["nota"])
    return {"achados": achados[:limite], "no_mapa": total, "com_contato": len(achados)}
