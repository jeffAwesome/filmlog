# Film Log

Static copy of my film log: every film watched, grouped by cinematographer and director.

- `films.json` is the log (title, year, directors, dps, watched date).
- `people.json` maps each director and DP to their IMDb id, for the IMDb links in the Cinematographers and Directors views. A name with no id links to an IMDb name search.
- `style.css` is the look.
- `python3 build.py` writes the site to `dist/index.html`.
- `dist/` is what gets deployed to Netlify.
- `netlify.toml` tells Netlify to run `python3 build.py` and publish `dist/` on every push.
