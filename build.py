"""Assemble le site ONYX Studio pour la date du jour (heure de Paris).

src/ contient toutes les pages, y compris les articles du Journal à venir.
Ce script copie dans public/ uniquement ce qui est publié à la date du jour :
les articles dont la date est passée, le Journal recomposé, les « À lire aussi »
et le plan du site pour Google. Lancé par Netlify à chaque mise en ligne.
"""
import json, os, re, shutil, sys
from datetime import datetime, timedelta
try:
    from zoneinfo import ZoneInfo
    NOW = datetime.now(ZoneInfo('Europe/Paris')).replace(tzinfo=None)
except Exception:  # pragma: no cover
    NOW = datetime.utcnow() + timedelta(hours=1)
if len(sys.argv) > 1:  # test : python3 build.py 2027-02-10
    NOW = datetime.fromisoformat(sys.argv[1])

SRC, OUT, SITE = 'src', 'public', 'https://onyxstudio.fr'
EDN = {'hiver': 'The Winter Edit', 'printemps': 'The Spring Edit', 'ete': 'The Summer Edit', 'automne': 'The Autumn Edit'}


def season(d):
    x = d + timedelta(days=7)
    md, y = x.month * 100 + x.day, x.year
    if md >= 1221: return 'hiver', y
    if md < 320: return 'hiver', y - 1
    if md < 621: return 'printemps', y
    if md < 922: return 'ete', y
    return 'automne', y


arts = json.load(open(f'{SRC}/journal-data.json'))
today = NOW.date()
pub = sorted([a for a in arts if datetime.fromisoformat(a['date']).date() <= today], key=lambda a: a['date'], reverse=True)
hidden = {a['path'] for a in arts} - {a['path'] for a in pub}

shutil.rmtree(OUT, ignore_errors=True)
shutil.copytree(SRC, OUT, ignore=shutil.ignore_patterns('journal-data.json', 'pages.json', 'covers.json', 'tarifs-base.json'))

# Tarifs : repris du Manager (prix et durées)
import tarifs
tarifs.run(OUT, SRC)
for p in hidden:
    shutil.rmtree(OUT + p, ignore_errors=True)


def unlink_hidden(html):
    # un lien vers un article pas encore paru devient du texte simple
    def rep(m):
        return m.group(2) if m.group(1).rstrip('/') in hidden else m.group(0)
    return re.sub(r'<a href="(/journal/[^"]+)">(.*?)</a>', rep, html, flags=re.S)


# Couverture de l'accueil : saison selon le calendrier français (quelques jours d'avance),
# puis une photo différente chaque mois à l'intérieur de la saison.
SN = {'hiver': 'Hiver', 'printemps': 'Printemps', 'ete': 'Été', 'automne': 'Automne'}
covers = json.load(open(f'{SRC}/covers.json'))
ck, cy = season(NOW)
lst = covers.get(ck) or covers['hiver']
mast = lst[(NOW.year * 12 + NOW.month - 1) % len(lst)].replace('{{ISSUE}}', f'{SN[ck]} {cy}')
hp = f'{OUT}/index.html'
h = open(hp).read()
open(hp, 'w').write(h.replace('<!--MAST-->', mast))

# Journal
k, y = season(NOW)
cur = f'{k}-{y}'
now_list = [a for a in pub if a['ed'] == cur]
past = {}
for a in pub:
    if a['ed'] != cur:
        past.setdefault(a['ed'], {'t': a['edt'], 'y': a['edy'], 'list': []})['list'].append(a)
mid = f'<section class="jed"><p class="cap">Édition en cours</p><h2>{EDN[k]} <i>{y}</i></h2></section>'
if now_list:
    mid += now_list[0]['feat']
    if len(now_list) > 1:
        mid += '<section class="svl"><div class="jg">' + ''.join(a['card'] for a in now_list[1:]) + '</div></section>'
else:
    mid += '<section class="state"><p class="lead">La nouvelle édition arrive bientôt.</p></section>'
if past:
    mid += '<section class="toc"><p class="cap">Les éditions précédentes</p>'
    for e in past.values():
        n = len(e['list'])
        mid += f'<details class="jar"><summary><span class="t">{e["t"]} <i>{e["y"]}</i></span><span class="cap">{n} article{"s" if n > 1 else ""}</span></summary>' + ''.join(a['li'] for a in e['list']) + '</details>'
    mid += '</section>'
jp = f'{OUT}/journal/index.html'
h = open(jp).read()
open(jp, 'w').write(h.replace('<!--JOURNAL-->', mid))

# « À lire aussi » de chaque article publié
for a in pub:
    rel = [x for x in pub if x['rub'] == a['rub'] and x['slug'] != a['slug']][:3]
    block = ('<section class="svl" style="background:#F6F1E8"><p class="cap">À lire aussi</p><div class="jg" style="margin-top:20px">' + ''.join(x['card'] for x in rel) + '</div></section>') if rel else ''
    fp = f'{OUT}{a["path"]}/index.html'
    h = open(fp).read()
    open(fp, 'w').write(h.replace('<!--REL-->', block))

# liens internes vers des articles à venir
for root, _, files in os.walk(OUT):
    for f in files:
        if f.endswith('.html'):
            fp = os.path.join(root, f)
            h = open(fp).read()
            h2 = unlink_hidden(h)
            if h2 != h:
                open(fp, 'w').write(h2)

# Plan du site
pages = [x['path'] for x in json.load(open(f'{SRC}/pages.json')) if x['path'] not in hidden]
urls = sorted(set(pages), key=lambda u: (u.count('/'), u))
open(f'{OUT}/sitemap.xml', 'w').write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + '\n'.join(f'  <url><loc>{SITE}{u}</loc></url>' for u in urls) + '\n</urlset>\n')

print(f'{NOW:%d/%m/%Y %H:%M} — couverture {SN[ck]} {cy} n°{(NOW.year * 12 + NOW.month - 1) % len(lst) + 1}, {len(pub)} articles publiés, {len(hidden)} à venir, {len(urls)} pages dans le plan du site')
