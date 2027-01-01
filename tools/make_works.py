#!/usr/bin/env python3
"""make_works.py (DICTO, with Claude (Anthropic)), 28 Dec 2026: one page per published work, for Google Scholar.

DICTO 28 Dec: "please prepare me to be able to be on and searched through google scholar" ... "yes do everything that will help".
Google Scholar's inclusion guidelines (scholar.google.com/intl/en/scholar/inclusion.html): each paper on its own URL, abstract
visible without login, Highwire Press meta tags (citation_title, citation_author, citation_publication_date, citation_pdf_url),
a text PDF of at most 5 MB, every paper reachable from the home page in at most ten links.

Input: a list of Zenodo concept record ids (one per line, '#' comments). For each, the LATEST version is read from Zenodo's public
API (title, date, DOI, description = abstract, files), so the page and the PDF are exactly what the DOI serves.
Output under OUT (the site root): works/<concept>/index.html, works/<concept>/<file>.pdf when the PDF is at most 5 MB,
works/index.html (all works, newest first), works/sitemap-works.xml. Large PDFs (the books): page with abstract and DOI link,
no citation_pdf_url (a light copy may be added later as works/<concept>/<name>-light.pdf; it is used if present and <= 5 MB).

Usage: make_works.py CONCEPTS.txt OUT [--only N]     Prints one line per work and FINAL ok only if every work got a page.
"""
import html, json, os, re, sys, time, urllib.request
import socket
# 28 Dec: this machine's IPv6 route to Zenodo times out (40 s a request before IPv4 answers in 10 s): use IPv4 only
_gai = socket.getaddrinfo
socket.getaddrinfo = lambda host, port, family=0, *a, **k: _gai(host, port, socket.AF_INET, *a, **k)

API = 'https://zenodo.org/api/records/%s/versions/latest'
SITE = 'https://dictospheres.com'
MAXPDF = 5 * 1024 * 1024
UA = {'User-Agent': 'dictospheres-works-builder/1.0'}
ORCID = '0009-0001-2620-2036'


def get(url, binary=False, tries=8):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                b = r.read()
                return b if binary else json.loads(b)
        except Exception as e:
            if k == tries - 1:
                raise
            time.sleep(10 * (k + 1))   # 28 Dec: Zenodo 504s last minutes


ALLOWED = {'p', 'i', 'em', 'b', 'strong', 'sub', 'sup', 'br', 'ul', 'ol', 'li'}


def clean(desc):
    """Zenodo description HTML -> safe HTML with only simple tags; links become plain text."""
    desc = re.sub(r'(?is)<(script|style).*?</\1>', '', desc or '')
    def tag(m):
        name = m.group(2).lower()
        return ('<%s%s>' % (m.group(1), name)) if name in ALLOWED else ''
    desc = re.sub(r'<\s*(/?)\s*([a-zA-Z0-9]+)[^>]*>', tag, desc).strip()
    # Zenodo descriptions often open with a note on the version ("Version 6 corrects ..."): not part of the abstract
    paras = re.findall(r'(?is)<p>.*?</p>', desc)
    if paras and ''.join(paras).strip() == re.sub(r'\s+(?=<p>)', '', desc).strip():
        note = re.compile(r'(?i)^(version\s*\d|this version|in version|v\d+\b|new in version|changes? in version|the new version)')
        while len(paras) > 1 and note.match(' '.join(plain(paras[0]))):
            paras.pop(0)
        desc = ''.join(paras)
    return desc


def plain(s):
    return html.unescape(re.sub(r'<[^>]+>', ' ', s or '')).split()


def esc(s):
    return html.escape(s or '', quote=True)


STYLE = """:root{--bg:#0a0b10;--text:#eef0f6;--muted:#9aa0b4;--gold:#e8c25a;--line:rgba(255,255,255,.12)}
*{box-sizing:border-box} body{margin:0;background:var(--bg);color:var(--text);font:17px/1.6 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:760px;margin:0 auto;padding:24px 16px 64px} .logo{width:64px;height:64px}
h1{font-size:30px;line-height:1.2;margin:8px 0 6px;color:var(--gold)} h2{color:var(--gold);font-size:22px;margin:28px 0 6px}
.meta{color:var(--muted);font-size:15px} a{color:var(--gold)}
.home{display:inline-flex;align-items:center;min-height:40px;padding:0 14px;margin:4px 0 10px;border-radius:20px;border:1px solid var(--line);background:rgba(255,255,255,.04);color:var(--text);text-decoration:none}
.btn{display:inline-block;margin:6px 8px 6px 0;padding:8px 14px;border-radius:18px;border:1px solid var(--gold);text-decoration:none}
li{margin:6px 0}"""



def palomar_links(home):
    """Zenodo concept id -> Palomar link (already HTML-escaped), read from the cards of the home page (1 Jan 2027)."""
    out = {}
    for line in open(home, encoding='utf-8') if os.path.exists(home) else []:
        c = re.search(r'class="doi-badge" href="https://doi\.org/10\.5281/zenodo\.(\d+)"', line)
        p = re.search(r'href="(https://palomar-registry\.org/entry\?[^"]+)"', line)
        if c and p:
            out[c.group(1)] = p.group(1)
    return out


PALOMAR = palomar_links(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'index.html'))

def page(w):
    t = esc(w['title'])
    tags = ['<meta name="citation_title" content="%s">' % t,
            '<meta name="citation_author" content="DICTO">',
            '<meta name="citation_author_orcid" content="https://orcid.org/%s">' % ORCID,
            '<meta name="citation_publication_date" content="%s">' % w['date'].replace('-', '/'),
            '<meta name="citation_online_date" content="%s">' % w['date'].replace('-', '/'),
            '<meta name="citation_doi" content="%s">' % esc(w['doi']),
            '<meta name="citation_publisher" content="Zenodo">',
            '<meta name="citation_language" content="%s">' % esc(w['lang']),
            '<meta name="citation_abstract_html_url" content="%s/works/%s/">' % (SITE, w['concept'])]
    if w['type'] == 'book':
        tags.append('<meta name="citation_book_title" content="%s">' % t)
    elif w['type'] == 'report':
        tags.append('<meta name="citation_technical_report_institution" content="DICTOspheres">')
    if w['pdf']:
        tags.append('<meta name="citation_pdf_url" content="%s/works/%s/%s">' % (SITE, w['concept'], esc(w['pdf'])))
    for k in w['keywords'][:12]:
        tags.append('<meta name="citation_keywords" content="%s">' % esc(k))
    desc = ' '.join(plain(w['abstract']))[:300]
    kind = {'book': 'Book', 'report': 'Report'}.get(w['type'], 'Paper')
    links = ''
    if w['pdf']:
        links += '<a class="btn" href="%s">PDF (version %s)</a>' % (esc(w['pdf']), esc(w['version']))
    links += '<a class="btn" href="https://doi.org/%s">DOI %s</a>' % (esc(w['doi']), esc(w['doi']))
    if w['concept'] in PALOMAR:
        links += '<a class="btn" href="%s">Lean on Palomar</a>' % PALOMAR[w['concept']]
    return f"""<!doctype html><html lang="{esc(w['lang'])}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{t} · DICTO</title>
<meta name="description" content="{esc(desc)}">
<meta name="author" content="DICTO">
<link rel="canonical" href="{SITE}/works/{w['concept']}/">
<link rel="icon" href="../../favicon.png">
{chr(10).join(tags)}
<style>{STYLE}</style></head><body><main>
<a class="home" href="../">← all works</a> <a class="home" href="../../">dictospheres.com</a><br>
<img class="logo" src="../../dicto-logo.png?v=2" alt="DICTO">
<h1>{t}</h1>
<p class="meta">DICTO · <a href="https://orcid.org/{ORCID}">ORCID {ORCID}</a> · {kind} · version {esc(w['version'])} · {esc(w['date'])} · licence {esc(w['license'])}</p>
<p>{links}</p>
<h2>Abstract</h2>
{w['abstract']}
<p class="meta">All versions: <a href="https://doi.org/{esc(w['concept_doi'])}">{esc(w['concept_doi'])}</a></p>
</main></body></html>
"""


SHORT = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'short_titles.json'))) if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'short_titles.json')) else {}

def listed(out):
    """Every work page on disk, newest first: the list and the sitemap are always built from all pages, so a run for one or a few
    works cannot shorten them (1 Jan 2027: a rebuild of #143 alone had left a list of one)."""
    ws = []
    base = os.path.join(out, 'works')
    for c in os.listdir(base):
        p = os.path.join(base, c, 'index.html')
        if not (c.isdigit() and os.path.exists(p)):
            continue
        s = open(p, encoding='utf-8').read()
        g = lambda k: html.unescape(re.search('<meta name="%s" content="([^"]*)"' % k, s).group(1))
        ws.append(dict(concept=c, title=g('citation_title'), date=g('citation_publication_date').replace('/', '-'), pdf='citation_pdf_url' in s))
    return sorted(ws, key=lambda w: (w['date'], w['concept']), reverse=True)


def main():
    src, out = sys.argv[1], sys.argv[2]
    only = int(sys.argv[sys.argv.index('--only') + 1]) if '--only' in sys.argv else None
    ids = [l.split('#')[0].strip() for l in open(src)]
    ids = [i for i in ids if i][:only]
    works, bad = [], []
    import threading
    from concurrent.futures import ThreadPoolExecutor
    lock = threading.Lock()
    def one(cid):
        try:
            r = get(API % cid)
            m = r['metadata']
            rt = (m.get('resource_type') or {})
            typ = rt.get('subtype') or rt.get('type') or 'publication'
            if rt.get('type') not in (None, 'publication'):
                print('SKIP', cid, 'type', rt.get('type')); return
            files = r.get('files') or []
            pdfs = [f for f in files if f['key'].lower().endswith('.pdf')]
            d = os.path.join(out, 'works', cid); os.makedirs(d, exist_ok=True)
            pdf = None
            if pdfs:
                f = max(pdfs, key=lambda f: f['size'])            # the paper itself, not a supplement
                light = os.path.join(d, f['key'][:-4] + '-light.pdf')
                if f['size'] <= MAXPDF:
                    p = os.path.join(d, f['key'])
                    if not (os.path.exists(p) and os.path.getsize(p) == f['size']):
                        open(p, 'wb').write(get(f['links']['self'], binary=True))
                    pdf = f['key']
                elif os.path.exists(light) and os.path.getsize(light) <= MAXPDF:
                    pdf = os.path.basename(light)
            lic = m.get('license') or {}
            w = dict(concept=cid, title=m['title'], date=m.get('publication_date', ''), doi=r.get('doi') or m.get('doi', ''),
                     concept_doi=r.get('conceptdoi') or '10.5281/zenodo.%s' % cid, version=m.get('version') or '1',
                     abstract=clean(m.get('description')), keywords=m.get('keywords') or [], pdf=pdf, type=typ,
                     lang=(m.get('language') or 'en')[:2] if (m.get('language') or 'en') not in ('eng',) else 'en',
                     license=lic.get('id', '').upper() if isinstance(lic, dict) else str(lic))
            # DICTO 28 Dec: practical titles on Scholar (short_titles.json, keyed by DOI); the long Zenodo title stays until each next version
            if w['doi'] in SHORT: w['title'] = SHORT[w['doi']]
            if not w['abstract'] or len(plain(w['abstract'])) < 20:
                with lock: bad.append((cid, 'no abstract'))
                print('BAD', cid, 'no abstract'); return
            open(os.path.join(d, 'index.html'), 'w').write(page(w))
            with lock: works.append(w)
            print('OK', cid, w['date'], 'pdf' if pdf else 'NO-PDF(%s)' % ('large' if pdfs else 'none'), w['title'][:70])
        except Exception as e:
            with lock: bad.append((cid, repr(e)[:120]))
            print('BAD', cid, repr(e)[:120])
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(one, ids))
    built = len(works)
    works = listed(out)
    items = '\n'.join('<li><a href="%s/">%s</a> <span class="meta">· %s</span></li>' % (w['concept'], esc(w['title']), esc(w['date']))
                      for w in works)
    open(os.path.join(out, 'works', 'index.html'), 'w').write(f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>All works · DICTO</title>
<meta name="description" content="Every paper and book by DICTO, each with its abstract, PDF and DOI.">
<meta name="author" content="DICTO">
<link rel="canonical" href="{SITE}/works/">
<link rel="icon" href="../favicon.png">
<style>{STYLE}</style></head><body><main>
<a class="home" href="../">← dictospheres.com</a><br>
<img class="logo" src="../dicto-logo.png?v=2" alt="DICTO">
<h1>All works</h1>
<p class="meta">DICTO · <a href="https://orcid.org/{ORCID}">ORCID {ORCID}</a> · {len(works)} papers and books, newest first; each with its abstract, PDF and DOI.</p>
<ul>
{items}
</ul>
</main></body></html>
""")
    sm = '\n'.join('  <url><loc>%s/works/%s/</loc><lastmod>%s</lastmod></url>' % (SITE, w['concept'], w['date']) for w in works)
    open(os.path.join(out, 'works', 'sitemap-works.xml'), 'w').write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        '  <url><loc>%s/works/</loc></url>\n%s\n</urlset>\n' % (SITE, sm))
    npdf = sum(1 for w in works if w['pdf'])
    print('BUILT %d now' % built)
    print('SUMMARY works %d (with PDF %d, without %d), failed %d' % (len(works), npdf, len(works) - npdf, len(bad)))
    for b in bad:
        print('  FAILED', *b)
    print('FINAL ok' if built and not bad else 'FINAL FAIL')


if __name__ == '__main__':
    main()
