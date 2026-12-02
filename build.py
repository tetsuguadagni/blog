#!/usr/bin/env python3
"""Build the blog.

posts/*.tex  ->  _site/posts/<slug>/index.html  (HTML via LaTeXML)
                 _site/posts/<slug>/<slug>.pdf   (PDF via latexmk)
             ->  _site/index.html                (newspaper-style index)

Post naming: posts/YYYY-MM-DD-some-slug.tex, or a folder
posts/YYYY-MM-DD-some-slug/main.tex if the post has images / a .bib file.
"""
import html
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

# ----- edit these -----------------------------------------------------------
SITE_TITLE = "The Marginal Notes"
TAGLINE = "Mathematics, set in type"
# -----------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parent
POSTS, ASSETS, OUT = ROOT / "posts", ROOT / "assets", ROOT / "_site"

# Latin Modern (the Computer Modern look) is copied from the system so the
# site is self-contained. Debian/Ubuntu: apt install fonts-lmodern
FONT_DIRS = [
    Path("/usr/share/fonts/opentype/lmodern"),
    Path("/usr/share/texmf/fonts/opentype/public/lm"),
    Path("/usr/share/texlive/texmf-dist/fonts/opentype/public/lm"),
    Path("/usr/share/fonts"),
]


def find_font(name):
    for d in FONT_DIRS:
        if d.is_dir():
            hit = next(d.rglob(name), None)
            if hit:
                return hit
    return None


FONTS = [
    "lmroman10-regular.otf",
    "lmroman10-italic.otf",
    "lmroman10-bold.otf",
    "lmroman10-bolditalic.otf",
]

MATHJAX_MML = "https://cdn.jsdelivr.net/npm/mathjax@3/es5/mml-chtml.js"
MATHJAX_TEX = "https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-chtml.js"

NAME = re.compile(r"^(\d{4}-\d{2}-\d{2})-(.+)$")


def esc(s):
    return html.escape(s, quote=True)


def find_posts():
    if not POSTS.is_dir():
        print("warning: no posts/ directory found; building an empty index")
        return
    for p in sorted(POSTS.iterdir()):
        if p.name.startswith((".", "_")):
            continue
        if p.is_file() and p.suffix == ".tex":
            yield p.stem, p
        elif p.is_dir() and (p / "main.tex").exists():
            yield p.name, p / "main.tex"


def flatten(fragment):
    """HTML fragment -> plain text; inline math becomes $alttext$."""
    fragment = re.sub(
        r'<math\b[^>]*?\balttext="([^"]*)"[^>]*>.*?</math>',
        lambda m: "$" + m.group(1) + "$",
        fragment,
        flags=re.S,
    )
    fragment = re.sub(r"<[^>]+>", " ", fragment)
    return re.sub(r"\s+", " ", html.unescape(fragment)).strip()


def clip(s, n=320):
    if len(s) <= n:
        return s
    return s[:n].rsplit(" ", 1)[0].rstrip(",;:") + "\u2026"


def run(cmd, cwd, timeout=240):
    """Run a command with no stdin (so nothing can wait for input) and a timeout."""
    print("  $ " + " ".join(cmd), flush=True)
    try:
        return subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
        return subprocess.CompletedProcess(cmd, 124, out + f"\n[timed out after {timeout}s]")


def build_pdf(src):
    """Compile in place (CI is ephemeral). Also produces the .bbl LaTeXML reads."""
    r = run(["latexmk", "-pdf", "-interaction=nonstopmode", "-halt-on-error", src.name], src.parent)
    pdf = src.with_suffix(".pdf")
    if r.returncode != 0 or not pdf.exists():
        print(f"  ! PDF build failed for {src.name}\n" + r.stdout[-1500:])
        return None
    return pdf


def build_html(src, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    r = run(["latexmlc", "--format=html5", "--timeout=200", f"--dest={dest}", src.name],
            src.parent, timeout=300)
    lines = r.stdout.strip().splitlines()
    # Show LaTeXML's errors and its final status line so failures are visible in CI.
    important = [l for l in lines if re.search(r"Fatal|Error:|^Status:|timed out", l)]
    if r.returncode != 0 or any("Fatal" in l or "Error:" in l for l in important):
        print(f"  ! LaTeXML reported problems for {src.name}")
        print("\n".join(("    " + l) for l in (important[:15] + lines[-25:])), flush=True)
    else:
        print("    " + (important[-1] if important else "LaTeXML ok"), flush=True)
    # Always show warnings and the summary line: an "empty" page usually has a hint here.
    extra = [l for l in lines if re.search(r"^Warning:|Conversion complete|Missing|missing file", l)]
    if extra:
        print("\n".join("    " + l for l in extra[:25]), flush=True)
    return dest.exists()


FOOTNOTE_JS = """<script>
/* Collect LaTeXML's hover-popup footnotes into a list at the end of the article. */
(function () {
  var host = document.querySelector('.ltx_page_content') || document.querySelector('.ltx_document') || document.body;

  /* Author address / email: amsart prints them at the end of the paper, not in a popup. */
  var pendingAddr = null;
  var authorNotes = document.querySelectorAll('.ltx_author_notes');
  if (authorNotes.length) {
    var addr = document.createElement('div');
    addr.className = 'addresses';
    authorNotes.forEach(function (an) {
      var block = document.createElement('div');
      block.className = 'addr';
      an.querySelectorAll('.ltx_contact').forEach(function (c) {
        var p = document.createElement('p');
        if (c.classList.contains('ltx_role_email')) {
          var l = document.createElement('em');
          l.textContent = 'Email address: ';
          p.appendChild(l);
        }
        Array.prototype.slice.call(c.childNodes).forEach(function (n) { p.appendChild(n); });
        block.appendChild(p);
      });
      if (block.childNodes.length) addr.appendChild(block);
      an.parentNode.removeChild(an);
    });
    if (addr.childNodes.length) pendingAddr = addr;   /* appended last, after footnotes and references */
  }

  var notes = document.querySelectorAll('.ltx_note.ltx_role_footnote');
  if (!notes.length) { if (pendingAddr) host.appendChild(pendingAddr); return; }
  var box = document.createElement('div');
  box.className = 'footnotes';
  notes.forEach(function (note, i) {
    var n = i + 1, content = note.querySelector('.ltx_note_content');
    if (!content) return;
    var p = document.createElement('p');
    p.className = 'fn';
    p.id = 'fn' + n;
    var num = document.createElement('a');
    num.className = 'fnnum';
    num.href = '#fnref' + n;
    num.textContent = n;
    p.appendChild(num);
    Array.prototype.slice.call(content.childNodes).forEach(function (c) {
      if (c.nodeType === 1 && (c.classList.contains('ltx_note_mark') || c.classList.contains('ltx_tag_note'))) return;
      p.appendChild(c);
    });
    box.appendChild(p);
    var ref = document.createElement('sup');
    ref.className = 'fnref';
    ref.id = 'fnref' + n;
    ref.innerHTML = '<a href="#fn' + n + '">' + n + '</a>';
    note.parentNode.replaceChild(ref, note);
  });
  /* Order: text, footnotes, references, addresses */
  var bib = host.querySelector('.ltx_bibliography');
  if (bib && bib.parentNode) bib.parentNode.insertBefore(box, bib); else host.appendChild(box);
  if (pendingAddr) host.appendChild(pendingAddr);
})();
</script>
"""


def decorate(page, slug, has_pdf):
    """Add our stylesheet, MathJax (Computer Modern math) and a tiny nav bar."""
    links = f'<a href="../../">&larr; {esc(SITE_TITLE)}</a>'
    if has_pdf:
        links += f'<a href="{esc(slug)}.pdf">PDF</a>'
    nav = f'<nav class="site-nav">{links}</nav>'
    head = (
        '<link rel="stylesheet" href="../../assets/amsart.css">\n'
        f'<script async src="{MATHJAX_MML}"></script>\n'
    )
    # End-of-proof mark: LaTeXML emits a filled U+220E; use an open square, flush right.
    page = page.replace("\u220e", '<span class="qed">\u25a1</span>')
    page = page.replace("</head>", head + "</head>", 1)
    page = page.replace("</body>", FOOTNOTE_JS + "</body>", 1)
    page = re.sub(r"(<body[^>]*>)", lambda m: m.group(1) + "\n" + nav, page, count=1)
    return page


def metadata(page):
    title = flatten(re.search(r"<h1[^>]*ltx_title_document[^>]*>(.*?)</h1>", page, re.S).group(1)) \
        if re.search(r"<h1[^>]*ltx_title_document", page) else "Untitled"
    authors = [flatten(a) for a in re.findall(r'class="ltx_personname">(.*?)</span>', page, re.S)]
    m = re.search(r'<div class="ltx_abstract">(.*?)</div>', page, re.S)
    abstract = ""
    if m:
        abstract = clip(flatten(re.sub(r"<h6.*?</h6>", "", m.group(1), flags=re.S)))
    return title, ", ".join(a for a in authors if a), abstract


MONTHS = ["Januar", "Februar", "M\u00e4rz", "April", "Mai", "Juni", "Juli",
          "August", "September", "Oktober", "November", "Dezember"]
WEEKDAYS = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]


def de_date(d):
    return f"{d.day}. {MONTHS[d.month - 1]} {d.year}"


def pretty_date(iso):
    return de_date(date.fromisoformat(iso))


def article_html(e, lead=False):
    h = "h2"
    parts = [f'<article class="{"lead" if lead else "story"}">']
    parts.append(f'<p class="kicker">{esc(pretty_date(e["date"]))}</p>')
    parts.append(f'<{h}><a href="posts/{esc(e["slug"])}/">{esc(e["title"])}</a></{h}>')
    if e["author"]:
        parts.append(f'<p class="byline">By {esc(e["author"])}</p>')
    if e["abstract"]:
        parts.append(f'<p>{esc(e["abstract"])}</p>')
    links = f'<a href="posts/{esc(e["slug"])}/">Lesen</a>'
    if e["pdf"]:
        links += f' &middot; <a href="posts/{esc(e["slug"])}/{esc(e["slug"])}.pdf">PDF</a>'
    parts.append(f'<p class="more">{links}</p>')
    parts.append("</article>")
    return "\n".join(parts)


def write_index(entries):
    entries.sort(key=lambda e: e["date"], reverse=True)
    today = date.today()
    body = []
    if entries:
        body.append(article_html(entries[0], lead=True))
        if len(entries) > 1:
            body.append('<section class="rest">')
            body.extend(article_html(e) for e in entries[1:])
            body.append("</section>")
    else:
        body.append("<p>Noch keine Artikel.</p>")

    needs_math = any("$" in e["title"] + e["abstract"] for e in entries)
    math = ""
    if needs_math:
        math = (
            "<script>window.MathJax={tex:{inlineMath:[['$','$']]}};</script>\n"
            f'<script async src="{MATHJAX_TEX}"></script>\n'
        )
    n = len(entries)
    spans = [f"{WEEKDAYS[today.weekday()]}, {de_date(today)}"]
    if TAGLINE:
        spans.append(TAGLINE)
    spans.append(f"{n} Artikel")
    dateline = "".join(f"<span>{esc(t)}</span>" for t in spans)
    page = f"""<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(SITE_TITLE)}</title>
<link rel="stylesheet" href="assets/index.css">
{math}</head>
<body>
<header class="masthead">
<h1>{esc(SITE_TITLE)}</h1>
<p class="dateline">{dateline}</p>
</header>
<main>
{chr(10).join(body)}
</main>
</body>
</html>
"""
    (OUT / "index.html").write_text(page, encoding="utf-8")


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ASSETS, OUT / "assets")
    fonts_out = OUT / "assets" / "fonts"
    fonts_out.mkdir(exist_ok=True)
    for f in FONTS:
        src_font = find_font(f)
        if src_font:
            shutil.copy(src_font, fonts_out / f)
        else:
            print(f"warning: {f} not found; falling back to system fonts")

    entries, failed = [], False
    for name, src in find_posts():
        m = NAME.match(name)
        if m:
            iso, slug = m.groups()
        else:
            iso, slug = date.today().isoformat(), name
            print(f"warning: {name} has no YYYY-MM-DD- prefix; using today's date")
        print(f"building {name}", flush=True)
        pdf = build_pdf(src)
        dest = OUT / "posts" / slug / "index.html"
        if not build_html(src, dest):
            print(f"  ! no HTML produced for {name}")
            failed = True
            continue
        if pdf:
            shutil.copy(pdf, dest.parent / f"{slug}.pdf")
        page = dest.read_text(encoding="utf-8")
        title, author, abstract = metadata(page)
        body_text = flatten(page[page.find("<body"):]) if "<body" in page else ""
        print(f"    HTML size {len(page)} bytes, {len(body_text)} characters of text", flush=True)
        if title == "Untitled":
            print(f"  ! {name}: HTML has no title; the conversion probably failed (see messages above)")
        dest.write_text(decorate(page, slug, bool(pdf)), encoding="utf-8")
        entries.append(dict(date=iso, slug=slug, title=title, author=author,
                            abstract=abstract, pdf=bool(pdf)))

    write_index(entries)
    print(f"done: {len(entries)} post(s) in {OUT}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
