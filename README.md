# LaTeX blog on GitHub Pages

Write posts as `.tex` files; a GitHub Action builds each one into

- an HTML page styled to look like a long page of `amsart` output (via LaTeXML + MathJax + Latin Modern), and
- a PDF (via `latexmk`),

plus a minimal, black-on-white, newspaper-style index.

## Use

1. Create a GitHub repo and push this folder to `main`.
2. In the repo: **Settings -> Pages -> Source: GitHub Actions**.
3. Add posts to `posts/`:
   - single file: `posts/YYYY-MM-DD-some-slug.tex`
   - or a folder with images / `.bib`: `posts/YYYY-MM-DD-some-slug/main.tex`
4. Push. The site appears at `https://<user>.github.io/<repo>/`.

Use `\documentclass{amsart}`, with `\title`, `\author` and (optionally) an `abstract`; the index uses these for the headline, byline and teaser. The date comes from the filename.

## Local build

```
sudo apt install latexmk latexml texlive-latex-recommended texlive-latex-extra texlive-science fonts-lmodern
python3 build.py
python3 -m http.server -d _site
```

Edit `SITE_TITLE` and `TAGLINE` at the top of `build.py`. Styling lives in `assets/amsart.css` (posts) and `assets/index.css` (index).

## Caveats

- HTML comes from LaTeXML, so exotic packages (TikZ, custom macros) may not translate; the PDF is always the faithful version. Failed HTML builds fail the workflow; failed PDF builds only skip the PDF link.
- If you use a custom domain or want absolute links, nothing here needs changing; all links are relative.
