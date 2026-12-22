"""Build the whole project documentation as one PDF: DocuMind-AI-Documentacion.pdf.

Joins the chapters (00 to 09) in one HTML page, draws the Mermaid diagrams and prints it with
headless Chrome (DevTools protocol), with page numbers and PDF bookmarks.

    cd backend && uv run --no-project --with markdown-it-py --with websockets \
        python ../documentacion/generar_pdf.py

Needs google-chrome and npm (it downloads mermaid once into a cache folder).
"""

import asyncio
import base64
import html
import json
import re
import shutil
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

import websockets
from markdown_it import MarkdownIt

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "DocuMind-AI-Documentacion.pdf"
CACHE = Path.home() / ".cache" / "documind-docs"
MERMAID_VERSION = "11.17.2"
REPO = "https://github.com/oeRusso/documind-ai/blob/main/"
DATE = "diciembre de 2026"
VERSION = "1.0 (22/12/2026)"

CHAPTER_FILE = re.compile(r"^(\d\d)-[\w-]+\.md$")


def mermaid_js() -> Path:
    target = CACHE / f"mermaid-{MERMAID_VERSION}.min.js"
    if not target.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(
                ["npm", "pack", f"mermaid@{MERMAID_VERSION}", "--silent"],
                cwd=tmp,
                check=True,
            )
            tarball = next(Path(tmp).glob("mermaid-*.tgz"))
            subprocess.run(
                ["tar", "xzf", tarball.name, "package/dist/mermaid.min.js"],
                cwd=tmp,
                check=True,
            )
            shutil.copyfile(Path(tmp) / "package/dist/mermaid.min.js", target)
    return target


def chapters() -> list[Path]:
    return sorted(p for p in HERE.glob("*.md") if CHAPTER_FILE.match(p.name))


def renderer() -> MarkdownIt:
    md = MarkdownIt("commonmark", {"html": True}).enable(["table", "strikethrough"])
    default_fence = md.renderer.rules["fence"]

    def fence(tokens, idx, options, env):  # type: ignore[no-untyped-def]
        token = tokens[idx]
        if token.info.strip() == "mermaid":
            return f'<figure class="diagram"><pre class="mermaid">{html.escape(token.content)}</pre></figure>\n'
        return default_fence(tokens, idx, options, env)

    md.renderer.rules["fence"] = fence
    return md


def fix_links(body: str) -> str:
    """Chapter links jump inside the PDF; links to the rest of the repo open it on GitHub."""

    def href(match: re.Match[str]) -> str:
        target = match.group(1)
        if target.startswith(("http://", "https://", "mailto:", "#")):
            return match.group(0)
        path, _, _anchor = target.partition("#")
        chapter = CHAPTER_FILE.match(Path(path).name)
        if chapter and "/" not in path:
            return f'href="#cap-{chapter.group(1)}"'
        if path == "README.md":
            return 'href="#indice"'
        resolved = (HERE / path).resolve().relative_to(HERE.parent)
        return f'href="{REPO}{resolved.as_posix()}"'

    body = re.sub(r'href="([^"]+)"', href, body)
    return re.sub(
        r'src="(imagenes/[^"]+)"',
        lambda m: f'src="{(HERE / m.group(1)).as_uri()}"',
        body,
    )


def build_html() -> str:
    md = renderer()
    toc: list[str] = []
    parts: list[str] = []
    for path in chapters():
        number = CHAPTER_FILE.match(path.name).group(1)  # type: ignore[union-attr]
        body = fix_links(md.render(path.read_text()))
        sections: list[str] = []

        def anchor(
            match: re.Match[str], number: str = number, sections: list[str] = sections
        ) -> str:
            level, title = match.group(1), match.group(2)
            if level == "1":
                return f'<h1 id="cap-{number}">{title}</h1>'
            ident = f"cap-{number}-{len(sections) + 1}"
            sections.append(f'<li><a href="#{ident}">{title}</a></li>')
            return f'<h2 id="{ident}">{title}</h2>'

        body = re.sub(r"<h([12])>(.*?)</h\1>", anchor, body)
        heading = re.search(r'<h1 id="[^"]+">(.*?)</h1>', body)
        title = heading.group(1) if heading else path.stem
        toc.append(
            f'<li><a href="#cap-{number}">{title}</a>'
            + (f"<ol>{''.join(sections)}</ol>" if sections else "")
            + "</li>"
        )
        parts.append(f'<section class="chapter">{body}</section>')

    style = (HERE / "pdf.css").read_text()
    return f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><title>DocuMind AI — Documentación del proyecto</title>
<style>{style}</style></head><body>
<section class="cover">
  <div class="cover-top">Documentación del proyecto</div>
  <h1 class="cover-title">DocuMind AI</h1>
  <p class="cover-subtitle">Plataforma multi-organización de consulta documental<br>con inteligencia artificial local</p>
  <div class="cover-author">
    <p class="name">Esteban Russo</p>
    <p>Analista de Sistemas · Desarrollador de software</p>
  </div>
  <dl class="cover-data">
    <dt>Sistema en producción</dt><dd>documind.esteban-russo.com</dd>
    <dt>Repositorio</dt><dd>github.com/oeRusso/documind-ai</dd>
    <dt>Versión del documento</dt><dd>{VERSION}</dd>
  </dl>
  <div class="cover-date">{DATE}</div>
</section>
<section class="toc" id="indice"><h1 class="toc-title">Índice</h1><ol>{"".join(toc)}</ol></section>
{"".join(parts)}
<script src="{mermaid_js().as_uri()}"></script>
<script>
  mermaid.initialize({{ startOnLoad: false, theme: "neutral", securityLevel: "loose",
    flowchart: {{ htmlLabels: true, useMaxWidth: true }}, fontFamily: "Inter, Segoe UI, Arial" }});
  // A diagram that would print at least 30 % bigger on a landscape page goes on one.
  const MM = 96 / 25.4;
  function markWide() {{
    for (const svg of document.querySelectorAll("pre.mermaid svg")) {{
      const box = svg.viewBox.baseVal;
      if (!box || !box.width) continue;
      const portrait = Math.min(178 * MM / box.width, 225 * MM / box.height, 1);
      const landscape = Math.min(265 * MM / box.width, 160 * MM / box.height, 1);
      // The headings (and a short lead paragraph) right above the diagram go with it: on a
      // landscape page when it is wide, or kept on one portrait page with it.
      const figure = svg.closest("figure");
      const page = document.createElement("div");
      // A thin strip (a chain of boxes) stays in the text: a landscape page would be empty.
      const tall = box.height * landscape / MM > 70;
      page.className = landscape > portrait * 1.3 && tall ? "wide" : "keep";
      figure.before(page);
      let lead = page.previousElementSibling;
      const taken = [];
      while (lead && taken.length < 4) {{
        const heading = /^H[2-4]$/.test(lead.tagName);
        const shortText = lead.tagName === "P" && lead.textContent.length < 400 &&
          lead.previousElementSibling && /^H[2-4]$/.test(lead.previousElementSibling.tagName);
        if (!heading && !shortText) break;
        taken.unshift(lead);
        lead = lead.previousElementSibling;
      }}
      page.append(...taken, figure);
    }}
  }}
  mermaid.run({{ querySelector: "pre.mermaid" }})
    .then(() => {{ markWide(); window.__ready = "ok"; }})
    .catch((e) => {{ window.__ready = "error: " + e; }});
</script>
</body></html>"""


FOOTER = """<div style="width:100%; font-size:8px; color:#666; padding:0 16mm;
display:flex; justify-content:space-between; font-family:Arial">
<span>DocuMind AI — Documentación del proyecto</span>
<span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>"""


def start_chrome() -> tuple[subprocess.Popen[bytes], str]:
    """Headless Chrome with the DevTools port open; returns it and the address of its tab."""
    profile = tempfile.mkdtemp()
    chrome = subprocess.Popen(
        ["google-chrome", "--headless=new", "--remote-debugging-port=9334",
         f"--user-data-dir={profile}", "--allow-file-access-from-files", "--no-first-run",
         "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )  # fmt: skip
    for _ in range(100):
        try:
            tabs = json.load(urllib.request.urlopen("http://127.0.0.1:9334/json"))
            break
        except OSError:
            time.sleep(0.2)
    return chrome, next(t for t in tabs if t["type"] == "page")["webSocketDebuggerUrl"]


async def print_pdf(page: Path, ws_url: str) -> bytes:
    async with websockets.connect(ws_url, max_size=200_000_000) as ws:
        counter = 0

        async def cdp(method: str, **params: object) -> dict:
            nonlocal counter
            counter += 1
            me = counter
            await ws.send(json.dumps({"id": me, "method": method, "params": params}))
            while True:
                message = json.loads(await ws.recv())
                if message.get("id") == me:
                    if "error" in message:
                        raise RuntimeError(message["error"])
                    return message.get("result", {})

        await cdp("Page.enable")
        await cdp("Page.navigate", url=page.as_uri())
        for _ in range(300):
            state = await cdp(
                "Runtime.evaluate",
                expression="window.__ready || ''",
                returnByValue=True,
            )
            ready = state["result"].get("value")
            if ready:
                break
            await asyncio.sleep(0.2)
        if ready != "ok":
            raise RuntimeError(f"Mermaid did not finish: {ready!r}")
        pdf = await cdp(
            "Page.printToPDF",
            printBackground=True,
            preferCSSPageSize=True,
            displayHeaderFooter=True,
            headerTemplate="<span></span>",
            footerTemplate=FOOTER,
            generateDocumentOutline=True,
            generateTaggedPDF=True,
        )
        return base64.b64decode(pdf["data"])


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "documentacion.html"
        page.write_text(build_html())
        chrome, ws_url = start_chrome()
        try:
            OUTPUT.write_bytes(asyncio.run(print_pdf(page, ws_url)))
        finally:
            chrome.terminate()
    print(f"PDF: {OUTPUT} ({OUTPUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
