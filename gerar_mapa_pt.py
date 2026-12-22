"""Atualiza mapa_pt.json: os stands de Portugal por distrito (dados © OpenStreetMap, licença ODbL).
Rodar de vez em quando: python gerar_mapa_pt.py"""
import json, os, time, urllib.parse, urllib.request, datetime
import cacador_pt

CAMPOS = ("name", "brand", "operator", "addr:city", "website", "contact:website", "email", "contact:email",
          "phone", "contact:phone", "mobile", "contact:mobile", "contact:whatsapp")
CONSULTA = ('[out:json][timeout:180];area["ISO3166-2"~"^PT-"]->.todos;'
            'foreach.todos->.d(make marca iso=d.u(t["ISO3166-2"]);out;nwr["shop"="car"](area.d);out tags;);')


def baixar():
    corpo = urllib.parse.urlencode({"data": CONSULTA}).encode()
    for tentativa in range(5):
        try:
            req = urllib.request.Request("https://overpass-api.de/api/interpreter", data=corpo,
                                         headers={"User-Agent": cacador_pt.AGENTE})
            with urllib.request.urlopen(req, timeout=240) as r:
                return json.load(r)["elements"]
        except Exception as e:
            print("tentativa", tentativa + 1, "falhou:", e)
            time.sleep(90)
    raise SystemExit("O mapa não respondeu. Nada foi mudado.")


def separar(elementos):
    distritos, atual = {}, None
    for e in elementos:
        if e["type"] == "marca":
            atual = e["tags"]["iso"].split("-")[1]
            distritos.setdefault(atual, [])
        elif atual:
            t = {k: v for k, v in e.get("tags", {}).items() if k in CAMPOS}
            if t:
                distritos[atual].append(t)
    return distritos


if __name__ == "__main__":
    d = separar(baixar())
    total = sum(map(len, d.values()))
    if total < 500:
        raise SystemExit("Vieram só %d stands, parece incompleto. Nada foi mudado." % total)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "mapa_pt.json"), "w", encoding="utf-8") as f:
        json.dump({"data": datetime.date.today().isoformat(), "distritos": d}, f, ensure_ascii=False, separators=(",", ":"))
    print("guardados", total, "stands em", len(d), "distritos")
