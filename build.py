#!/usr/bin/env python3
"""Build the static Film Log: films.json + style.css -> dist/index.html"""
import json, re, sys, datetime, pathlib
here = pathlib.Path(__file__).parent
css = (here / "style.css").read_text()
films = json.loads((here / "films.json").read_text())
data = json.dumps(films, ensure_ascii=False).replace("<", "\\u003c")
# people.json maps a name to its IMDb id (nm...). Names without an id link to an IMDb name search.
people_file = here / "people.json"
people = json.loads(people_file.read_text()) if people_file.exists() else {}
people = {" ".join(k.lower().split()): v for k, v in people.items()}
people_data = json.dumps(people, ensure_ascii=False).replace("<", "\\u003c")
updated = datetime.date.today().strftime("%b %-d, %Y")
extra = """
.page { grid-template-columns: minmax(0, 1fr); max-width: 860px; }
"""
js = r"""
(function () {
  "use strict";
  var films = __DATA__;
  var people = __PEOPLE__;
  var pendingFocus = null, allOpen = true;
  function $(id) { return document.getElementById(id); }
  function el(tag, attrs) {
    var n = document.createElement(tag);
    if (attrs) for (var k in attrs) {
      if (k === "text") n.textContent = attrs[k];
      else if (k === "class") n.className = attrs[k];
      else if (k.slice(0, 2) === "on") n.addEventListener(k.slice(2), attrs[k]);
      else n.setAttribute(k, attrs[k]);
    }
    for (var i = 2; i < arguments.length; i++) {
      var c = arguments[i];
      if (c == null) continue;
      n.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
    }
    return n;
  }
  function keyOf(name) { return String(name).trim().toLowerCase().replace(/\s+/g, " "); }
  function plural(n, w) { return n + " " + w + (n === 1 ? "" : "s"); }
  function fmtDate(iso) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(iso || "")) return "";
    var p = iso.split("-");
    return new Date(+p[0], +p[1] - 1, +p[2]).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
  }
  function group(list, field) {
    var map = {}, order = [];
    list.forEach(function (f) {
      (f[field].length ? f[field] : [""]).forEach(function (name) {
        var k = keyOf(name);
        if (!map[k]) { map[k] = { key: k, name: name, films: [] }; order.push(k); }
        map[k].films.push(f);
      });
    });
    return order.map(function (k) { return map[k]; }).sort(function (a, b) {
      if (!a.key !== !b.key) return a.key ? -1 : 1;
      return b.films.length - a.films.length || a.name.localeCompare(b.name);
    });
  }
  function countNames(field) {
    var s = {};
    films.forEach(function (f) { f[field].forEach(function (n) { s[keyOf(n)] = 1; }); });
    return Object.keys(s).length;
  }
  function currentView() {
    var h = location.hash.replace("#", "");
    return h === "cinematographers" || h === "directors" ? h : "log";
  }
  function matches(f, q) {
    return !q || (f.title + " " + f.directors.join(" ") + " " + f.dps.join(" ") + " " + (f.year || "")).toLowerCase().indexOf(q) !== -1;
  }
  function jumpTo(view, name) {
    pendingFocus = keyOf(name);
    $("filter").value = "";
    if (currentView() === view) render(); else location.hash = view;
  }
  function nameLinks(arr, toView) {
    var span = el("span");
    if (!arr.length) { span.appendChild(el("span", { class: "sub", text: "not recorded" })); return span; }
    arr.forEach(function (n, i) {
      if (i) span.appendChild(document.createTextNode(", "));
      span.appendChild(el("button", { type: "button", class: "link", text: n,
        title: "Show every logged film with " + n, onclick: function () { jumpTo(toView, n); } }));
    });
    return span;
  }
  function imdbLink(name) {
    var id = people[keyOf(name)];
    return el("a", { class: "imdb", target: "_blank", rel: "noopener",
      href: id ? "https://www.imdb.com/name/" + id + "/" : "https://www.imdb.com/find/?s=nm&q=" + encodeURIComponent(name),
      title: (id ? "Open " + name + " on IMDb" : "Search IMDb for " + name), text: "IMDb \u2197" });
  }
  function yr(f) { return f.year ? el("span", { class: "yr", text: String(f.year) }) : null; }
  function renderLog(list) {
    var ul = el("ul", { class: "log" });
    list.slice().sort(function (a, b) {
      return (b.watched || "").localeCompare(a.watched || "") || (b.added || 0) - (a.added || 0);
    }).forEach(function (f) {
      ul.appendChild(el("li", null,
        el("div", { class: "date", text: fmtDate(f.watched) || "No date" }),
        el("div", null,
          el("div", { class: "title" }, f.title, yr(f)),
          el("div", { class: "credits" },
            el("span", null, el("span", { class: "tag", text: "Dir" }), nameLinks(f.directors, "directors")),
            el("span", null, el("span", { class: "tag", text: "DP" }), nameLinks(f.dps, "cinematographers"))))));
    });
    return ul;
  }
  function renderTree(list, field) {
    var other = field === "dps" ? "directors" : "dps";
    var otherView = field === "dps" ? "directors" : "cinematographers";
    var otherTag = field === "dps" ? "Dir" : "DP";
    var missing = field === "dps" ? "Cinematographer not recorded" : "Director not recorded";
    var wrap = el("div", { class: "tree" });
    group(list, field).forEach(function (g) {
      var seen = {}, partners = [];
      g.films.forEach(function (f) { f[other].forEach(function (n) { if (!seen[keyOf(n)]) { seen[keyOf(n)] = 1; partners.push(n); } }); });
      // A rewatch is a second log entry for the same film: list each film once, with its watch count.
      var byFilm = {}, unique = [];
      g.films.forEach(function (f) {
        var k = keyOf(f.title) + "|" + (f.year || "");
        if (!byFilm[k]) { byFilm[k] = { film: f, watches: 0 }; unique.push(byFilm[k]); }
        byFilm[k].watches++;
      });
      var summary = el("summary", null,
        el("span", { class: "name", text: g.key ? g.name : missing }),
        el("span", { class: "count", text: plural(unique.length, "film") }));
      if (g.key) summary.appendChild(imdbLink(g.name));
      if (partners.length) summary.appendChild(el("span", { class: "with", text: (field === "dps" ? "Shot for " : "Shot by ") + partners.join(", ") }));
      var branch = el("ul", { class: "branch" });
      unique.sort(function (a, b) { return (a.film.year || 9999) - (b.film.year || 9999) || a.film.title.localeCompare(b.film.title); }).forEach(function (u) {
        var f = u.film;
        branch.appendChild(el("li", null,
          el("div", { class: "ft" }, f.title, yr(f),
            u.watches > 1 ? el("span", { class: "rewatch", text: "watched " + u.watches + "\u00d7" }) : null),
          el("div", { class: "sub" }, el("span", { class: "tag", text: otherTag + " " }), nameLinks(f[other], otherView))));
      });
      var d = el("details", { "data-key": g.key }, summary, branch);
      d.open = allOpen;
      wrap.appendChild(d);
    });
    return wrap;
  }
  function render() {
    var v = currentView(), q = $("filter").value.trim().toLowerCase();
    document.querySelectorAll("nav.tabs a").forEach(function (a) {
      if (a.getAttribute("data-view") === v) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    });
    $("btnExpand").hidden = v === "log";
    $("btnExpand").textContent = allOpen ? "Collapse all" : "Expand all";
    var view = $("view");
    view.textContent = "";
    var shown = films.filter(function (f) { return matches(f, q); });
    if (!shown.length) { view.appendChild(el("p", { class: "hint", text: films.length ? "Nothing matches that filter." : "No films logged yet." })); return; }
    view.appendChild(v === "log" ? renderLog(shown) : renderTree(shown, v === "cinematographers" ? "dps" : "directors"));
    if (pendingFocus != null) {
      var key = pendingFocus; pendingFocus = null;
      var hit = Array.prototype.filter.call(view.querySelectorAll("details"), function (d) { return d.getAttribute("data-key") === key; })[0];
      if (hit) { hit.open = true; hit.classList.add("hit"); hit.scrollIntoView({ block: "center" }); }
    }
  }
  $("nLog").textContent = String(films.length);
  $("nDp").textContent = String(countNames("dps"));
  $("nDir").textContent = String(countNames("directors"));
  $("filter").addEventListener("input", render);
  $("btnExpand").addEventListener("click", function () { allOpen = !allOpen; render(); });
  window.addEventListener("hashchange", render);
  render();
})();
""".replace("__DATA__", data).replace("__PEOPLE__", people_data)

missing = sorted({n for f in films for n in f["directors"] + f["dps"] if " ".join(n.lower().split()) not in people})
if missing:
    print("no IMDb id in people.json (linking to search instead):", ", ".join(missing))

def names(field):
    return len({" ".join(n.lower().split()) for f in films for n in f[field]})
def pl(n, w): return f"{n} {w}{'' if n == 1 else 's'}"
# A rewatch is a second entry for the same film, so count distinct title + year.
distinct = len({(" ".join(f["title"].lower().split()), f.get("year")) for f in films})
totals = f"{pl(distinct,'film')} / {pl(names('dps'),'cinematographer')} / {pl(names('directors'),'director')} / updated {updated}"

html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Film Log</title>
<meta name="description" content="A log of films watched, grouped by cinematographer and director.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Big+Shoulders+Display:wght@600;800&family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600&display=swap" rel="stylesheet">
<style>{css}{extra}</style>
</head>
<body>
<div class="page">
  <header class="top">
    <h1>Film Log</h1>
    <div class="totals">{totals}</div>
  </header>
  <main>
    <nav class="tabs" aria-label="Views">
      <a href="#log" data-view="log">Log <span class="n" id="nLog"></span></a>
      <a href="#cinematographers" data-view="cinematographers">Cinematographers <span class="n" id="nDp"></span></a>
      <a href="#directors" data-view="directors">Directors <span class="n" id="nDir"></span></a>
    </nav>
    <div class="toolbar">
      <input type="search" id="filter" placeholder="Filter by film or name" aria-label="Filter by film or name">
      <button type="button" class="small" id="btnExpand" hidden>Collapse all</button>
    </div>
    <section class="view" id="view"></section>
    <noscript><p class="hint">This page needs JavaScript to show the log.</p></noscript>
  </main>
</div>
<script>{js}</script>
</body>
</html>
"""
(here / "dist").mkdir(exist_ok=True)
(here / "dist" / "index.html").write_text(html)
print("built", len(films), "films ->", here / "dist" / "index.html")
