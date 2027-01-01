"""Reprend sur le site ce qui est saisi dans ONYX Manager > Contenus & tarifs :
nom, prix et durée de chaque prestation, et la phrase signature de l'accueil.

src/tarifs-base.json décrit ces contenus tels qu'ils sont écrits dans les pages.
À chaque construction, on lit MANAGER_TARIFS ; pour chaque valeur modifiée, on remplace
l'ancienne aux endroits connus (cartes des rubriques et des tarifs, en-tête et titre de la page
de la prestation, description Google, données structurées). Les articles du Journal ne sont pas touchés.
Si le Manager ne répond pas, le site garde son contenu actuel.
"""
import html
import json
import os
import re
import urllib.request

MANAGER_TARIFS = os.environ.get("MANAGER_TARIFS", "https://onyx-manager-test.osc-fr1.scalingo.io/tarifs.json")
SAFE = re.compile(r"^[0-9A-Za-zÀ-ÿŒœ€ ,.;:!?+\-–—·&'’/()%]{1,160}$")


def E(s):
    return html.escape(s, quote=False)


def fetch(url=MANAGER_TARIFS):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "onyx-site-build"}), timeout=15) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as e:
        print(f"Tarifs : Manager injoignable ({e}), contenus actuels conservés")
        return None


def ok(v, n):
    return bool(v) and len(v) <= n and SAFE.match(v)


def changes(base, live):
    by = {s["id"]: s for s in live.get("services", []) if isinstance(s, dict) and s.get("id")}
    out = []
    for b in base:
        l = by.get(b["id"])
        if not l:
            continue
        n = (l.get("n") or "").strip()
        p = (l.get("p") or "").strip()
        d = (l.get("dur") or "").strip()
        n = n if ok(n, 90) else b["n"]
        p = p if ok(p, 60) else b["p"]
        d = d if (d == "" or ok(d, 40)) else b["dur"]
        if (n, p, d) != (b["n"], b["p"], b["dur"]):
            out.append((b, n, p, d))
    return out


def num(p):
    m = re.fullmatch(r"(\d+)\s*€", p.replace("\u00a0", " "))
    return int(m.group(1)) if m else None


def split_name(n):
    if " — " in n:
        a, b = n.split(" — ", 1)
        return f'<span class="n un">{E(a)}</span><span class="usub">{E(b)}</span>'
    return f'<span class="n un">{E(n)}</span>'


def apply(h, b, n, p, d, own=False):
    on, op, od = b["n"], E(b["p"]), E(b["dur"])
    P, D = E(p), E(d)
    hits = 0

    def row(m):
        nonlocal hits
        seg = m.group(0)
        head = m.group(1)
        new_head = f'<span class="n">{E(n)}</span>' if head.startswith('<span class="n">') else split_name(n)
        seg = new_head + seg[len(head):]
        k = seg.rfind(f'<span class="cap">{op}</span>')
        if k >= 0:
            seg = seg[:k] + f'<span class="cap">{P}</span>' + seg[k + len(f'<span class="cap">{op}</span>'):]
        if od != D:
            if od:
                seg = seg.replace(f'opacity:.6">{od} · ', f'opacity:.6">{D} · ' if D else 'opacity:.6">', 1)
                seg = seg.replace(f'opacity:.6">{od}</span>', f'opacity:.6">{D}</span>' if D else 'opacity:.6"></span>', 1)
        hits += 1
        return seg

    heads = [re.escape(f'<span class="n">{E(on)}</span>')]
    if " — " in on:
        a, s2 = on.split(" — ", 1)
        heads.append(re.escape(f'<span class="n un">{E(a)}</span><span class="usub">{E(s2)}</span>'))
    for pat in heads:
        h = re.sub("(" + pat + r").*?(?=</a>|</div>)", row, h, flags=re.S)

    # page de la prestation
    tag = f'>{E(on)}</h1><p class="cap" style="margin-bottom:24px">'
    old = " · ".join(x for x in (op, od) if x)
    if own and tag + old + "</p>" in h:
        h = h.replace(tag + old + "</p>", f'>{E(n)}</h1><p class="cap" style="margin-bottom:24px">' + " · ".join(x for x in (P, D) if x) + "</p>")
        h = h.replace(f"Tarif : {op}.", f"Tarif : {P}.")
        h = h.replace(f"<title>{E(on)} à Marseille", f"<title>{E(n)} à Marseille")
        h = h.replace(f'content="{E(on)} à Marseille', f'content="{E(n)} à Marseille')
        h = h.replace(f'"name":"{on}"', f'"name":"{n}"')
        o, nn = num(b["p"]), num(p)
        if o is not None and nn is not None:
            h = h.replace(f'"offers":{{"@type":"Offer","price":{o},', f'"offers":{{"@type":"Offer","price":{nn},')
        hits += 1
    return h, hits


def tagline(h, old, new):
    h = h.replace(f'<p class="huge">« {E(old)} »</p>', f'<p class="huge">« {E(new)} »</p>')
    a = old.split(". ", 1)
    if len(a) == 2:
        b = new.split(". ", 1)
        nf = f"{E(b[0])}.<br>{E(b[1])}" if len(b) == 2 else E(new)
        h = h.replace(f'<p class="ftg">{E(a[0])}.<br>{E(a[1])}</p>', f'<p class="ftg">{nf}</p>')
    return h


def run(out_dir, src_dir="src"):
    meta = json.load(open(f"{src_dir}/tarifs-base.json"))
    base, tag0 = meta["services"], meta["tagline"]
    live = fetch()
    if live is None:
        return
    todo = changes(base, live)
    tag1 = (live.get("tagline") or "").strip()
    tag1 = tag1 if tag1 != tag0 and ok(tag1, 160) else None
    if not todo and not tag1:
        print("Contenus & tarifs : identiques au Manager")
        return
    total = 0
    for root, _, files in os.walk(out_dir):
        if os.sep + "journal" in root:
            continue
        for f in files:
            if not f.endswith(".html"):
                continue
            fp = os.path.join(root, f)
            rel = os.path.relpath(root, out_dir).replace(os.sep, "/")
            h = h0 = open(fp, encoding="utf-8").read()
            for b, n, p, d in todo:
                h, k = apply(h, b, n, p, d, own=bool(b.get("slug")) and rel == b["slug"])
                total += k
            if tag1:
                h = tagline(h, tag0, tag1)
            if h != h0:
                open(fp, "w", encoding="utf-8").write(h)
    msg = [f"{b['n']} → {n} · {p} · {d}" for b, n, p, d in todo] + ([f"phrase signature → {tag1}"] if tag1 else [])
    print("Contenus repris du Manager : " + " ; ".join(msg) + f" ({total} emplacements)")
