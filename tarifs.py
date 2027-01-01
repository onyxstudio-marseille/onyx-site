"""Met à jour prix et durées du site à partir des tarifs saisis dans ONYX Manager.

src/tarifs-base.json décrit les tarifs tels qu'ils sont écrits dans les pages.
Au moment de la construction, on lit MANAGER_TARIFS ; pour chaque prestation dont le prix ou la durée
a changé, on remplace l'ancienne valeur aux endroits connus (cartes, en-tête de page, description, données Google).
Si le Manager ne répond pas, le site garde ses tarifs actuels.
"""
import html
import json
import os
import re
import urllib.request

MANAGER_TARIFS = os.environ.get("MANAGER_TARIFS", "https://onyx-manager-test.osc-fr1.scalingo.io/tarifs.json")
SAFE = re.compile(r"^[0-9A-Za-zÀ-ÿ€ ,.+\-–·'’/()]{1,60}$")
E = html.escape


def fetch(url=MANAGER_TARIFS):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "onyx-site-build"}), timeout=15) as r:
            data = json.loads(r.read().decode("utf-8"))
        return {s["id"]: s for s in data.get("services", []) if isinstance(s, dict) and s.get("id")}
    except Exception as e:
        print(f"Tarifs : Manager injoignable ({e}), tarifs actuels conservés")
        return None


def changes(base, live):
    out = []
    for b in base:
        l = live.get(b["id"])
        if not l:
            continue
        p = (l.get("p") or "").strip()
        d = (l.get("dur") or "").strip()
        if not p or not SAFE.match(p) or (d and not SAFE.match(d)):
            continue
        if p != b["p"] or (d and d != b["dur"]):
            out.append((b, p, d or b["dur"]))
    return out


def num(p):
    m = re.fullmatch(r"(\d+)\s*€", p.replace("\u00a0", " "))
    return int(m.group(1)) if m else None


def apply(h, b, p, d):
    n, op, od = E(b["n"], quote=False), E(b["p"], quote=False), E(b["dur"], quote=False)
    P, D = E(p, quote=False), E(d, quote=False)
    hits = 0
    # 1. lignes des cartes : nom, puis durée, puis prix avant la fin de la ligne
    def row(m):
        nonlocal hits
        seg = m.group(0)
        if op:
            k = seg.rfind(f'<span class="cap">{op}</span>')
            if k >= 0:
                seg = seg[:k] + f'<span class="cap">{P}</span>' + seg[k + len(f'<span class="cap">{op}</span>'):]
                hits += 1
        if od and od != D:
            seg = seg.replace(f'opacity:.6">{od}', f'opacity:.6">{D}', 1)
        return seg
    names = [r'<span class="n">' + re.escape(n) + r'</span>']
    if ' — ' in b["n"]:
        a, s2 = (E(x, quote=False) for x in b["n"].split(' — ', 1))
        names.append(r'<span class="n un">' + re.escape(a) + r'</span><span class="usub">' + re.escape(s2) + r'</span>')
    for pat in names:
        h = re.sub(pat + r'.*?(?=</a>|</div>)', row, h, flags=re.S)
    # 2. en-tête de la page de la prestation
    old = ' · '.join(x for x in (op, od) if x)
    new = ' · '.join(x for x in (P, D) if x)
    tag = f'>{n}</h1><p class="cap" style="margin-bottom:24px">'
    if tag + old + '</p>' in h:
        h = h.replace(tag + old + '</p>', tag + new + '</p>')
        hits += 1
        # 3. description Google de cette page
        h = h.replace(f'Tarif : {op}.', f'Tarif : {P}.')
        # 4. données structurées
        on, nn = num(b["p"]), num(p)
        if on is not None and nn is not None:
            h = h.replace(f'"offers":{{"@type":"Offer","price":{on},', f'"offers":{{"@type":"Offer","price":{nn},')
    return h, hits


def run(out_dir, src_dir="src"):
    base = json.load(open(f"{src_dir}/tarifs-base.json"))
    live = fetch()
    if live is None:
        return
    todo = changes(base, live)
    if not todo:
        print("Tarifs : identiques au Manager")
        return
    total = 0
    for root, _, files in os.walk(out_dir):
        for f in files:
            if not f.endswith(".html"):
                continue
            fp = os.path.join(root, f)
            h = open(fp, encoding="utf-8").read()
            h0 = h
            for b, p, d in todo:
                h, k = apply(h, b, p, d)
                total += k
            if h != h0:
                open(fp, "w", encoding="utf-8").write(h)
    print("Tarifs mis à jour depuis le Manager : " + ", ".join(f"{b['n']} → {p}" for b, p, _ in todo) + f" ({total} emplacements)")
