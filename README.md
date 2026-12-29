# ONYX Studio — site public

Site de https://www.onyxstudio.fr, maquillage permanent à Marseille.

- `src/` : toutes les pages du site, y compris les articles du Journal à venir.
- `build.py` : assemble le site du jour dans `public/` (articles parus, Journal, « À lire aussi »,
  couverture de saison, plan du site). Netlify le lance à chaque mise en ligne.
- `.github/workflows/article-du-mardi.yml` : chaque mardi matin et le 1er du mois,
  demande à Netlify de reconstruire le site (secret `NETLIFY_BUILD_HOOK`).
