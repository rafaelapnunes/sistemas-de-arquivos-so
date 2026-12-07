"""Gera os PDFs de entrega a partir dos textos em Markdown e dos slides em HTML.

Roda no Windows (ou em qualquer sistema com Chrome ou Edge), a partir da raiz do
repositório::

    python scripts/build_pdf.py

Um ``.md`` vira HTML com o estilo de documento A4 (tabelas, figuras embutidas e
links relativos trocados pelos endereços no GitHub) e é impresso pelo navegador
em modo headless; um ``.html`` (os slides) é impresso como está, com o tamanho
de página que ele mesmo define. Depende do pacote ``markdown`` (requirements.txt).
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import markdown
from markdown.extensions.toc import slugify_unicode

REPO = Path(__file__).resolve().parent.parent
GITHUB = "https://github.com/rafaelapnunes/sistemas-de-arquivos-so/blob/main/"
AUTHOR = "Rafaela Pacheco Nunes"

#: Documentos de entrega: (origem, PDF, linha de autoria abaixo do título ou None).
DOCUMENTS = [
    ("docs/PARTE1_GFS.md", "docs/PARTE1_GFS.pdf", "Trabalho 3, Parte 1"),
    ("docs/ANALISE_PARTE2.md", "docs/ANALISE_PARTE2.pdf", "Trabalho 3, Parte 2"),
    ("docs/slides/parte1.html", "docs/SLIDES_PARTE1.pdf", None),
    ("docs/slides/parte2.html", "docs/SLIDES_PARTE2.pdf", None),
]

BROWSERS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "google-chrome",
    "chromium",
    "msedge",
]

CSS = """
@page { size: A4; margin: 20mm 18mm 20mm 18mm;
        @bottom-center { content: counter(page); font-size: 9pt; color: #555; } }
body { font-family: "Segoe UI", "Calibri", sans-serif; font-size: 10.5pt; line-height: 1.45;
       color: #1a1a1a; text-align: justify; hyphens: auto; }
h1 { font-size: 19pt; color: #1A365D; margin: 0 0 4pt 0; text-align: left; line-height: 1.2; }
.byline { color: #555; font-size: 10pt; margin: 0 0 14pt 0; text-align: left; }
h2 { font-size: 14pt; color: #1A365D; border-bottom: 1.5px solid #2B6CB0; padding-bottom: 2pt;
     margin: 18pt 0 8pt 0; break-after: avoid; }
h3 { font-size: 11.5pt; color: #2B6CB0; margin: 12pt 0 6pt 0; break-after: avoid; }
p { margin: 0 0 7pt 0; orphans: 3; widows: 3; }
ul, ol { margin: 0 0 8pt 0; padding-left: 18pt; }
li { margin-bottom: 4pt; }
code { font-family: "Cascadia Mono", "Consolas", monospace; font-size: 9pt; background: #f1f4f8;
       padding: 0 2px; border-radius: 2px; }
a { color: #2B6CB0; text-decoration: none; }
table { border-collapse: collapse; width: 100%; margin: 4pt 0 10pt 0; font-size: 8.8pt;
        text-align: left; break-inside: auto; }
thead { display: table-header-group; }
tr { break-inside: avoid; }
th { background: #1A365D; color: white; font-weight: 600; padding: 3pt 5pt; }
th code { background: transparent; color: white; padding: 0; }
td { padding: 2.5pt 5pt; border-bottom: 0.5px solid #d5dbe3; }
tbody tr:nth-child(even) td { background: #f6f8fb; }
img { display: block; max-width: 100%; max-height: 80mm; margin: 6pt auto 2pt auto; }
p:has(> img) { text-align: center; break-inside: avoid; margin-bottom: 2pt; }
p:has(> img) + p > em:only-child, table + p > em:only-child { display: block; text-align: center; font-size: 9pt; color: #444;
                                   margin-bottom: 10pt; }
strong { color: #000; }
"""


def find_browser() -> str:
    """Primeiro Chrome ou Edge encontrado.

    Raises:
        FileNotFoundError: Se nenhum navegador compatível estiver instalado.
    """
    for candidate in BROWSERS:
        if Path(candidate).is_file() or shutil.which(candidate):
            return candidate
    raise FileNotFoundError("Chrome ou Edge não encontrado; instale um deles para gerar os PDFs.")


def markdown_to_html(source: Path, byline: str | None) -> str:
    """Converte um texto em Markdown no HTML do documento A4.

    Imagens viram caminhos absolutos (o navegador as embute no PDF) e links
    relativos viram endereços no GitHub, que continuam funcionando no PDF.
    """
    text = source.read_text(encoding="utf-8")

    def fix_link(match: re.Match) -> str:
        bang, label, target = match.groups()
        if target.startswith(("http", "#", "mailto:")):
            return match.group(0)
        path_part, _, anchor = target.partition("#")
        path = (source.parent / path_part).resolve()
        if bang:
            return f"![{label}]({path.as_uri()})"
        rel = path.relative_to(REPO).as_posix()
        return f"[{label}]({GITHUB}{rel}{'#' + anchor if anchor else ''})"

    text = re.sub(r"(!?)\[([^\]]*)\]\(([^)\s]+)\)", fix_link, text)
    if byline:
        title, rest = text.split("\n", 1)
        line = f"{AUTHOR} · Sistemas Operacionais · {byline} · dezembro de 2026"
        text = f'{title}\n\n<p class="byline">{line}</p>\n{rest}'
    body = markdown.markdown(
        text,
        extensions=["tables", "toc", "md_in_html"],
        extension_configs={"toc": {"slugify": slugify_unicode}},
    )
    title = re.sub(r"<[^>]+>", "", markdown.markdown(text.split("\n", 1)[0]))
    return (
        f'<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><title>{title}</title>'
        f"<style>{CSS}</style></head><body>{body}</body></html>"
    )


def print_pdf(browser: str, html: Path, pdf: Path) -> None:
    """Imprime um HTML em PDF com o navegador em modo headless."""
    pdf.unlink(missing_ok=True)
    subprocess.run(
        [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--no-pdf-header-footer",
            "--allow-file-access-from-files",
            f"--print-to-pdf={pdf}",
            html.resolve().as_uri(),
        ],
        check=True,
        capture_output=True,
    )
    if not pdf.is_file():
        raise RuntimeError(f"o navegador não gerou {pdf}")


def main(argv: list[str] | None = None) -> int:
    """Gera os PDFs pedidos (por padrão, todos os de ``DOCUMENTS``)."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("sources", nargs="*", help="origens a gerar (padrão: todas)")
    args = parser.parse_args(argv)
    wanted = [d for d in DOCUMENTS if not args.sources or d[0] in args.sources]
    browser = find_browser()
    with tempfile.TemporaryDirectory() as scratch:
        for source_name, pdf_name, byline in wanted:
            source, pdf = REPO / source_name, REPO / pdf_name
            if source.suffix == ".md":
                html = Path(scratch) / f"{source.stem}.html"
                html.write_text(markdown_to_html(source, byline), encoding="utf-8")
                print_pdf(browser, html, pdf)
            else:
                print_pdf(browser, source, pdf)
            print(f"{pdf.relative_to(REPO)} gerado")
    return 0


if __name__ == "__main__":
    sys.exit(main())
