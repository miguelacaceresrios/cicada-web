"""Genera el manual de la web a partir de los textos del repo de CICADA.

    python build.py                      # lee ../cicada/docs
    python build.py C:/ruta/a/cicada     # o el repo que digas

Escribe `manual/`: la portada del manual, el lenguaje completo y una página
por guía. Los textos salen del repo, así que el manual nunca se queda atrás:
cuando cambian las guías o el lenguaje, se vuelve a generar y ya.
"""

import html
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / 'cicada'
DOCS = REPO / 'docs'
OUT = HERE / 'manual'
GITHUB = 'https://github.com/miguelacaceresrios/cicada'
DOWNLOAD = GITHUB + '/releases/latest/download/cicada-setup.exe'
BASE_WEB = 'https://miguelacaceresrios.github.io/cicada-web/manual/'


# ── Markdown, lo justo para estos textos ─────────────────────────────────

def slug(text):
    text = re.sub(r'<[^>]+>', '', text).lower()
    for a, b in zip('áéíóúüñ', 'aeiouun'):
        text = text.replace(a, b)
    text = re.sub(r'[^a-z0-9 -]', '', text)
    return re.sub(r'\s+', '-', text.strip())


def inline(text, links):
    """`código`, **negrita**, *cursiva* y [enlaces](destino)."""
    parts = re.split(r'(`[^`]+`)', text)
    out = []
    for part in parts:
        if part.startswith('`') and part.endswith('`') and len(part) > 1:
            out.append('<code>' + html.escape(part[1:-1]) + '</code>')
            continue
        part = html.escape(part, quote=False)
        part = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', part)
        part = re.sub(r'(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])', r'<em>\1</em>', part)

        def link(m):
            label, target = m.group(1), m.group(2)
            target = links.get(target, target)
            outside = target.startswith('http')
            extra = ' rel="noopener"' if outside else ''
            return f'<a href="{html.escape(target)}"{extra}>{label}</a>'

        part = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', link, part)
        out.append(part)
    return ''.join(out)


def cells(row):
    """Las celdas de una fila de tabla; las barras dentro de `código` no
    separan."""
    row = row.strip().strip('|')
    cells, current, code = [], '', False
    for ch in row:
        if ch == '`':
            code = not code
        if ch == '|' and not code:
            cells.append(current.strip())
            current = ''
        else:
            current += ch
    cells.append(current.strip())
    return cells


def markdown(text, links=None):
    """Devuelve (html, títulos [(nivel, texto, id)], título principal)."""
    links = links or {}
    lines = text.replace('\r\n', '\n').split('\n')
    out, toc, title = [], [], None
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        # Código.
        if line.startswith('```'):
            lang = line[3:].strip() or 'text'
            body = []
            i += 1
            while i < len(lines) and not lines[i].startswith('```'):
                body.append(lines[i])
                i += 1
            i += 1
            code = html.escape('\n'.join(body))
            out.append(f'<pre class="code" data-lang="{lang}"><code>{code}</code></pre>')
            continue
        # Títulos.
        m = re.match(r'^(#{1,4}) (.*)$', line)
        if m:
            level, words = len(m.group(1)), m.group(2).strip()
            label = inline(words, links)
            if level == 1 and title is None:
                title = words
                out.append(f'<h1>{label}</h1>')
            else:
                anchor = slug(words)
                toc.append((level, label, anchor))
                out.append(f'<h{level} id="{anchor}"><a class="anchor" href="#{anchor}">{label}</a></h{level}>')
            i += 1
            continue
        # Imágenes: ![texto](ruta), solas en su línea.
        m = re.match(r'^!\[([^\]]*)\]\(([^)]+)\)\s*$', line.strip())
        if m:
            alt, src = html.escape(m.group(1)), html.escape(m.group(2))
            out.append(f'<figure class="shot"><img src="{src}" alt="{alt}" loading="lazy" '
                       f'style="width:100%;height:auto;border-radius:8px;display:block"></figure>')
            i += 1
            continue
        # Tablas.
        if line.lstrip().startswith('|'):
            rows = []
            while i < len(lines) and lines[i].lstrip().startswith('|'):
                rows.append(lines[i])
                i += 1
            head = cells(rows[0])
            body = [cells(r) for r in rows[2:]]
            t = ['<div class="table"><table><thead><tr>']
            t += [f'<th>{inline(c, links)}</th>' for c in head]
            t.append('</tr></thead><tbody>')
            for r in body:
                t.append('<tr>' + ''.join(f'<td>{inline(c, links)}</td>' for c in r) + '</tr>')
            t.append('</tbody></table></div>')
            out.append(''.join(t))
            continue
        # Citas: en las guías, el reto de cada paso.
        if line.startswith('>'):
            quote = []
            while i < len(lines) and lines[i].startswith('>'):
                quote.append(lines[i][1:].strip())
                i += 1
            out.append(f'<blockquote><span class="tag">prueba</span>{inline(" ".join(quote), links)}</blockquote>')
            continue
        # Listas, con líneas de continuación indentadas.
        if re.match(r'^[-*] ', line):
            items = []
            while i < len(lines) and (re.match(r'^[-*] ', lines[i]) or (lines[i].startswith('  ') and items)):
                if re.match(r'^[-*] ', lines[i]):
                    items.append(lines[i][2:].strip())
                else:
                    items[-1] += ' ' + lines[i].strip()
                i += 1
            out.append('<ul>' + ''.join(f'<li>{inline(it, links)}</li>' for it in items) + '</ul>')
            continue
        # Párrafo: líneas seguidas hasta un hueco u otra cosa.
        para = []
        while i < len(lines) and lines[i].strip() and not re.match(r'^(```|#{1,4} |\||>|[-*] )', lines[i]):
            para.append(lines[i].strip())
            i += 1
        out.append(f'<p>{inline(" ".join(para), links)}</p>')
    return '\n'.join(out), toc, title


# ── Páginas ──────────────────────────────────────────────────────────────

def guides():
    found = []
    for path in sorted((DOCS / 'guias').glob('[0-9][0-9]-*.md')):
        text = path.read_text(encoding='utf-8')
        title = re.search(r'^# (.+)$', text, re.M).group(1).strip()
        summary = ''
        for block in text.split('\n\n')[1:]:
            if block.strip() and not block.startswith('#'):
                summary = ' '.join(block.split())
                break
        found.append({'file': path, 'num': path.stem[:2], 'slug': path.stem,
                      'title': title, 'summary': summary})
    return found


def sidebar(root, current, guide_list, language_toc):
    def item(href, label, key):
        on = ' class="on"' if key == current else ''
        return f'<li><a{on} href="{root}{href}">{label}</a></li>'

    sub = ''.join(
        f'<li><a href="{root}lenguaje.html#{a}">{label}</a></li>'
        for level, label, a in language_toc if level == 2)
    lang_open = ' open' if current == 'lenguaje' else ''
    guides_open = ' open' if current.startswith('guia') or current == 'inicio' else ''
    g = ''.join(item(f'guias/{x["slug"]}.html', f'<span class="num">{x["num"]}</span>{html.escape(x["title"])}',
                     'guia-' + x['num']) for x in guide_list)
    return f'''<nav class="side" aria-label="manual">
  <a class="home" href="{root}../">cicada</a>
  <ul>
    {item('', 'Empezar', 'inicio')}
  </ul>
  <details{guides_open}><summary>Guías</summary><ul>{g}</ul></details>
  <details{lang_open}><summary>Lenguaje</summary><ul>{item('lenguaje.html', 'Todo en una página', 'lenguaje')}{sub}</ul></details>
  <p class="out"><a href="{root}../descargar.html">descargar</a> · <a href="{GITHUB}" rel="noopener">código</a></p>
</nav>'''


def page(root, title, body, side, toc=None, extra_head=''):
    on_page = ''
    if toc:
        entries = ''.join(
            f'<li class="l{level}"><a href="#{a}">{label}</a></li>'
            for level, label, a in toc if level <= 3)
        on_page = f'<aside class="toc" aria-label="en esta página"><p>en esta página</p><ul>{entries}</ul></aside>'
    return f'''<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} · manual de cicada</title>
<meta name="theme-color" content="#8fd3c9">
<link rel="icon" href="{root}../favicon.ico" sizes="any">
<link rel="icon" href="{root}../favicon.png" type="image/png">
<link rel="apple-touch-icon" href="{root}../apple-touch-icon.png">
<meta property="og:type" content="website">
<meta property="og:title" content="{html.escape(title)} · manual de cicada">
<meta property="og:description" content="El manual de CICADA: guías paso a paso y el lenguaje completo.">
<meta property="og:url" content="{BASE_WEB}">
<meta property="og:image" content="https://miguelacaceresrios.github.io/cicada-web/lana/banner.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="cicada, bordado en rojo y oro sobre un ornamento de hojas, bayas y flores">
<meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="{root}estilo.css">
{extra_head}</head>
<body>
<div class="frame">
{side}
<main>
{body}
</main>
{on_page}
</div>
<script src="{root}manual.js"></script>
</body>
</html>
'''


def start_page(guide_list):
    cards = ''.join(
        f'<a class="card" href="guias/{g["slug"]}.html"><span class="num">{g["num"]}</span>'
        f'<strong>{html.escape(g["title"])}</strong><span>{inline(g["summary"], {})}</span></a>'
        for g in guide_list)
    return f'''<p class="eyebrow">manual</p>
<h1>Escribe un tema en cinco minutos</h1>
<p class="lead">CICADA es un lenguaje para escribir hardcore, gabber y hakken como texto. Lo escribes, suena al momento, se ve con visuales que siguen la música y sale en WAV o en vídeo.</p>
<ol class="pasos">
  <li><a href="{DOWNLOAD}"><b>1</b><strong>Instala</strong><span>Baja <code>cicada-setup.exe</code> y ábrelo.</span></a></li>
  <li><a href="#primera-pieza"><b>2</b><strong>Escribe</strong><span>En Studio, <code>Ctrl+N</code> y pega tu primera pieza.</span></a></li>
  <li><a href="guias/01-primeros-pasos.html"><b>3</b><strong>Sigue</strong><span>Las guías van del primer kick al diseño de sonido.</span></a></li>
</ol>

<h2 id="instalar"><a class="anchor" href="#instalar">Instalar</a></h2>
<p>Descarga <a href="{DOWNLOAD}">cicada-setup.exe</a> y ábrelo: es un instalador normal, sin permisos de administrador. Si Windows lo detiene, pulsa <em>Más información</em> y luego <em>Ejecutar de todas formas</em>. Después Studio se actualiza solo.</p>

<h2 id="primera-pieza"><a class="anchor" href="#primera-pieza">Tu primera pieza</a></h2>
<p>Abre CICADA Studio, pulsa <code>Ctrl+N</code>, pega esto y dale a <code>F5</code>:</p>
<pre class="code" data-lang="cicada"><code>bpm 190
length 4

kick  X...x...X...x... dist 0.9
snare ....x.......x...
hat   x?x?x?x?x?x?x?x? gain 0.5</code></pre>
<p>Cada línea es una pista. <code>x</code> es un golpe, <code>X</code> un golpe fuerte, <code>?</code> uno que a veces suena y <code>.</code> un silencio. Los pasos se reparten a lo largo de un compás. Cambia algo y se oye al instante.</p>

<h2 id="guias"><a class="anchor" href="#guias">Guías</a></h2>
<p>Paso a paso, de la primera pieza al diseño de sonido. Son las mismas que hay dentro de Studio.</p>
<div class="cards">{cards}</div>

<h2 id="studio"><a class="anchor" href="#studio">Atajos de Studio</a></h2>
<div class="table"><table><thead><tr><th>Tecla</th><th>Qué hace</th></tr></thead><tbody>
<tr><td><code>F5</code></td><td>Reproducir o pausar</td></tr>
<tr><td><code>Ctrl+S</code></td><td>Guardar</td></tr>
<tr><td><code>Ctrl+N</code></td><td>Pieza nueva, en otra pestaña</td></tr>
<tr><td><code>Ctrl+O</code></td><td>Abrir una pieza</td></tr>
<tr><td><code>Ctrl+W</code></td><td>Cerrar la pestaña</td></tr>
<tr><td><code>Ctrl+Tab</code></td><td>Pasar a la pestaña siguiente</td></tr>
<tr><td><code>F1</code></td><td>Abrir o cerrar las guías</td></tr>
</tbody></table></div>
<p>Cerrar Studio nunca pierde nada: lo que no hayas guardado vuelve tal cual al abrirlo.</p>

<h2 id="audio"><a class="anchor" href="#audio">Traer audio</a></h2>
<p>Con <em>importar</em> traes un archivo (wav, mp3, flac, ogg o m4a) o un enlace de YouTube, SoundCloud o Bandcamp. En el importador eliges el tramo, detectas el tempo y lo troceas; luego lo tocas con <code>sample</code>. La guía <a href="guias/08-samples.html">Samples</a> lo cuenta paso a paso.</p>

<h2 id="exportar"><a class="anchor" href="#exportar">Exportar</a></h2>
<p><em>exportar</em> saca la pieza en WAV, o en MP4 con las visuales. Para el vídeo hace falta FFmpeg, y Studio ofrece instalarlo si no está.</p>

<h2 id="terminal"><a class="anchor" href="#terminal">Desde la terminal</a></h2>
<p>Si al instalar marcaste usar <code>cicada</code> desde la terminal:</p>
<div class="table"><table><thead><tr><th>Comando</th><th>Qué hace</th></tr></thead><tbody>
<tr><td><code>cicada check pieza.cicada</code></td><td>Comprueba la pieza y la resume, sin generar audio</td></tr>
<tr><td><code>cicada play pieza.cicada</code></td><td>La reproduce</td></tr>
<tr><td><code>cicada render pieza.cicada -o pieza.wav</code></td><td>La guarda en WAV</td></tr>
<tr><td><code>cicada video pieza.cicada</code></td><td>Vídeo MP4 con visuales (necesita FFmpeg)</td></tr>
<tr><td><code>cicada frame pieza.cicada</code></td><td>Un fotograma del vídeo, para ver cómo queda</td></tr>
</tbody></table></div>

<h2 id="lenguaje"><a class="anchor" href="#lenguaje">El lenguaje entero</a></h2>
<p>Todo lo que entiende CICADA, con sus rangos y sus valores por defecto, está en <a href="lenguaje.html">una sola página</a>: tiempo, sonidos y estilos, forma del sonido, efectos, patrones, samples y visuales.</p>
'''


def guide_page(g, prev, nxt):
    body, toc, title = markdown(g['file'].read_text(encoding='utf-8'), {'LANGUAGE.md': '../lenguaje.html'})
    body = body.replace('<h1>', f'<p class="eyebrow">guía {g["num"]}</p><h1>', 1)
    nav = '<nav class="pager">'
    nav += f'<a href="{prev["slug"]}.html">‹ {html.escape(prev["title"])}</a>' if prev else '<span></span>'
    nav += f'<a href="{nxt["slug"]}.html">{html.escape(nxt["title"])} ›</a>' if nxt else '<a href="../lenguaje.html">El lenguaje entero ›</a>'
    nav += '</nav>'
    return body + nav, toc, title


def main():
    if not DOCS.is_dir():
        sys.exit(f'No encuentro {DOCS}: pasa la ruta del repo de CICADA.')
    (OUT / 'guias').mkdir(parents=True, exist_ok=True)
    # Las imágenes de las guías van al lado de sus páginas.
    if (DOCS / 'guias' / 'img').is_dir():
        shutil.copytree(DOCS / 'guias' / 'img', OUT / 'guias' / 'img', dirs_exist_ok=True)
    guide_list = guides()
    lang_body, lang_toc, lang_title = markdown(
        (DOCS / 'LANGUAGE.md').read_text(encoding='utf-8'),
        {'ARCHITECTURE.md': GITHUB + '/blob/master/docs/ARCHITECTURE.md'})

    (OUT / 'index.html').write_text(
        page('', 'Empezar', start_page(guide_list), sidebar('', 'inicio', guide_list, lang_toc)),
        encoding='utf-8', newline='\n')
    (OUT / 'lenguaje.html').write_text(
        page('', 'Lenguaje', lang_body, sidebar('', 'lenguaje', guide_list, lang_toc), lang_toc),
        encoding='utf-8', newline='\n')
    for k, g in enumerate(guide_list):
        prev = guide_list[k - 1] if k > 0 else None
        nxt = guide_list[k + 1] if k + 1 < len(guide_list) else None
        body, toc, title = guide_page(g, prev, nxt)
        side = sidebar('../', 'guia-' + g['num'], guide_list, lang_toc)
        (OUT / 'guias' / f'{g["slug"]}.html').write_text(
            page('../', title, body, side, toc), encoding='utf-8', newline='\n')
    print(f'manual: {2 + len(guide_list)} páginas en {OUT}')


if __name__ == '__main__':
    main()
