#!/usr/bin/env python3
"""Render the one-page edition of an issue: site/news/w<week>.webp, 1400x1812.

This is the cover shown in the Newsletters tab. It is a newspaper front page
built as HTML and screenshotted, so it uses the same faces as the site
(Newsreader, Barlow Condensed, IBM Plex Mono) from the local fontsource
packages -- fonts.googleapis.com is not reachable from here.

    python3 tools/make_pager.py <week>

Content comes from the issue object itself via tools/dump_issue.js, and the
standings and counters come from archive.json, so the page cannot disagree
with the site. Anything that does not fit is trimmed a whole block at a time
by the renderer, never mid-sentence.
"""
import json, re, subprocess, sys, pathlib
from collections import Counter, defaultdict

ROOT = pathlib.Path(__file__).resolve().parents[2]       # /home/claude
SITE = ROOT / 'site'
FONTS = ROOT / 'ogfonts/node_modules/@fontsource'
W, H = 1400, 1812

PAPER, INK, RUST, MUTED, LINE = '#faf8f5', '#1d1715', '#9c3218', '#6b625c', '#ddd6cf'


def face(family, path, weight=400, style='normal'):
    return ("@font-face{font-family:'%s';font-weight:%d;font-style:%s;"
            "src:url('file://%s') format('woff2');font-display:block}"
            % (family, weight, style, path))


def fonts_css():
    n = FONTS / 'newsreader/files'
    b = FONTS / 'barlow-condensed/files'
    m = FONTS / 'ibm-plex-mono/files'
    out = []
    for w in (400, 500, 600, 700):
        out.append(face('News', n / ('newsreader-latin-%d-normal.woff2' % w), w))
        out.append(face('News', n / ('newsreader-latin-%d-italic.woff2' % w), w, 'italic'))
    for w in (500, 600, 700):
        out.append(face('Barlow', b / ('barlow-condensed-latin-%d-normal.woff2' % w), w))
    for w in (400, 500, 600):
        out.append(face('Mono', m / ('ibm-plex-mono-latin-%d-normal.woff2' % w), w))
    return ''.join(out)


R = lambda x: int(round(x + 1e-9))


def league(week, year=2026):
    """Standings, counters and this week's games, straight from the archive."""
    d = json.loads((SITE / 'archive.json').read_text())
    M, rows = d['mgrs'], d['tw']
    BR_REG, BR_CON = 0, 2

    rec = defaultdict(lambda: [0, 0, 0.0, 0.0])
    for t in rows:
        if t[0] == year and t[2] == BR_REG:
            r = rec[M[t[3]]]
            r[0 if t[5] == 1 else 1] += 1
            r[2] += t[6]
    for t in rows:
        if t[0] == year and t[2] == BR_REG:
            rec[M[t[4]]][3] += t[6]
    table = sorted(([m] + v for m, v in rec.items()),
                   key=lambda r: (-r[1], -r[3]))

    by = defaultdict(dict)
    for t in rows:
        by[(t[0], t[1], t[2])][t[3]] = t
    seen, games = set(), []
    for t in rows:
        k = (t[0], t[1], t[2], tuple(sorted((t[3], t[4]))))
        if k in seen:
            continue
        seen.add(k)
        o = by[(t[0], t[1], t[2])].get(t[4])
        if o is None:
            continue
        w, l = (t, o) if t[5] == 1 else (o, t)
        games.append(dict(y=t[0], w=t[1], br=t[2], W=M[w[3]], wp=w[6], L=M[l[3]], lp=l[6]))

    # the board as it stood at the end of this week, not as it stands today
    elig = sorted([g for g in games if g['br'] != BR_CON and (g['y'], g['w']) <= (year, week)],
                  key=lambda g: (g['y'], g['w']))
    sq, fresh, repeat = Counter(), 0, 0
    for g in elig:
        s = (R(g['wp']), R(g['lp']))
        if g['y'] == year and g['w'] == week:
            fresh += s not in sq
            repeat += s in sq
        sq[s] += 1
    # "never repeated" is the share of claimed squares that have come up exactly once
    once = sum(1 for v in sq.values() if v == 1)

    wk = [g for g in games if g['y'] == year and g['w'] == week]
    wk.sort(key=lambda g: (g['br'] == BR_CON, -g['wp']))
    return dict(table=table, fresh=fresh, repeat=repeat, claimed=len(sq),
                games=len(elig), never=round(100.0 * once / len(sq), 1), week_games=wk)


def esc(s):
    return s


def build_html(week, data, L, mvp=None):
    issue, hl = data['issue'], data['hl']
    yr = issue.get('yr', 2026)

    def sec(label):
        return '<div class="sec">%s</div>' % label

    def paras(body, cls='p'):
        return ''.join('<p class="%s blk">%s</p>' % (cls, p) for p in body)

    # ---- left column -------------------------------------------------
    left = [sec('Lead'), '<h2 class="hed blk">%s</h2>' % issue['head']]
    left.append(paras(issue['lead']))

    rows = []
    for g in L['week_games']:
        tag = '%d&#8211;%d' % (R(g['wp']), R(g['lp']))
        note = ''
        for rc in issue.get('recaps', []):
            if rc['w'] == g['W']:
                note = re.sub(r'^<strong>[^<]*</strong>\s*', '', rc['note'])
                break
        rows.append(
            '<div class="game blk"><div class="sc">%s</div><div class="gt">'
            '<b>%s def. %s</b>, %.2f&#8211;%.2f. <span class="dim">%s</span></div></div>'
            % (tag, g['W'], g['L'], g['wp'], g['lp'], note))
    if rows:
        left.append(sec('Week %d &middot; Game by game' % week) + ''.join(rows))

    for key in ('trade', 'night', 'ladder', 'mvp'):
        c = issue.get(key)
        if c:
            left.append(sec(c['title']) + paras(c['body']))

    # ---- right column ------------------------------------------------
    trs = []
    for i, (m, w, l, pf, pa) in enumerate(L['table']):
        trs.append('<tr class="%s"><td class="mg">%s</td><td class="nm">%d&#8211;%d</td>'
                   '<td class="nm %s">%.2f</td><td class="nm dim">%.2f</td></tr>'
                   % ('hi' if i == 0 or i == len(L['table']) - 1 else '',
                      m, w, l, 'rust' if i == 0 else '', pf, pa))
    right = [sec('Standings &middot; After week %d' % week),
             '<table class="st blk"><tr class="hd"><td>Manager</td><td class="nm">W&#8211;L</td>'
             '<td class="nm">PF</td><td class="nm">PA</td></tr>%s</table>' % ''.join(trs)]
    for key in ('fall', 'watch'):
        c = issue.get(key)
        if c:
            right.append(sec(c['title']) + paras(c['body']))
    if mvp:
        mrows = ''.join('<tr><td class="rk">%d</td><td class="mg">%s</td>'
                        '<td class="nm %s">%.2f</td></tr>'
                        % (i + 1, n, 'rust' if i == 0 else '', v)
                        for i, (n, v) in enumerate(mvp))
        right.append(sec('The final ladder') +
                     '<table class="st mv blk"><tr class="hd"><td class="rk">#</td><td>Player</td>'
                     '<td class="nm">MVP</td></tr>%s</table>' % mrows)

    stats = [(L['fresh'], 'New squares', True), (L['repeat'], 'Repeat' if L['repeat'] == 1 else 'Repeats', False),
             (L['claimed'], 'Squares claimed', False), (L['games'], 'Games counted', False),
             ('%.1f%%' % L['never'], 'Never repeated', False)]
    statbar = ''.join('<div class="cell"><div class="num %s">%s</div><div class="lab">%s</div></div>'
                      % ('rust' if r else '', n, lab) for n, lab, r in stats)

    return """<!doctype html><meta charset="utf-8"><style>
%(fonts)s
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:%(W)dpx;height:%(H)dpx;background:%(PAPER)s;color:%(INK)s;
  font-family:'News',Georgia,serif;-webkit-font-smoothing:antialiased}
.page{width:%(W)dpx;height:%(H)dpx;padding:68px 72px 54px;display:flex;flex-direction:column;overflow:hidden}
.top{display:flex;justify-content:space-between;font-family:'Mono',monospace;font-size:12px;
  letter-spacing:.17em;text-transform:uppercase;color:%(MUTED)s}
.mast{font-weight:700;font-size:80px;line-height:.98;letter-spacing:-.025em;margin:10px 0 0 -4px}
.kick{font-family:'Mono',monospace;font-size:14px;letter-spacing:.15em;text-transform:uppercase;
  color:%(RUST)s;margin-top:13px}
.rule{height:3px;background:%(INK)s;margin-top:16px}
.bar{display:flex;border-bottom:1px solid %(LINE)s}
.cell{flex:1;padding:16px 0 14px;text-align:center;border-right:1px solid %(LINE)s}
.cell:last-child{border-right:none}
.num{font-weight:600;font-size:40px;line-height:1}
.lab{font-family:'Mono',monospace;font-size:10.5px;letter-spacing:.15em;text-transform:uppercase;
  color:%(MUTED)s;margin-top:7px}
.rust{color:%(RUST)s}
.cols{display:flex;gap:42px;flex:1;min-height:0;margin-top:22px}
.col{overflow:hidden}
.col.l{width:788px}
.col.r{flex:1}
.sec{font-family:'Mono',monospace;font-size:11.5px;letter-spacing:.16em;text-transform:uppercase;
  color:%(RUST)s;border-bottom:1px solid %(LINE)s;padding-bottom:7px;margin:21px 0 12px}
.col>.sec:first-child{margin-top:0}
.hed{font-weight:600;font-size:35px;line-height:1.1;letter-spacing:-.015em;margin-bottom:12px}
.p{font-size:15.4px;line-height:1.52;text-align:justify;margin-bottom:9px;hyphens:auto}
.col.r .p{font-size:14.6px;line-height:1.5}
.dim{color:%(MUTED)s}
.game{display:flex;gap:15px;padding:9px 0;border-bottom:1px solid %(LINE)s;font-size:14.6px;line-height:1.46}
.game:last-child{border-bottom:none}
.sc{font-family:'Barlow',sans-serif;font-weight:700;font-size:20px;color:%(RUST)s;
  width:92px;flex:none;letter-spacing:.01em;padding-top:1px}
.st{width:100%%;border-collapse:collapse;font-size:14.2px}
.st td{padding:5.5px 7px;border-bottom:1px solid %(LINE)s}
.st .hd td{font-family:'Mono',monospace;font-size:10px;letter-spacing:.14em;text-transform:uppercase;
  color:%(MUTED)s;border-bottom:1px solid %(INK)s}
.st .nm{text-align:right;font-variant-numeric:tabular-nums}
.st .hi{background:#f2ece5}
.st .mg{font-weight:500}
.st .rk{color:%(MUTED)s;width:26px;font-size:12px}
.mv td{padding:5px 7px}
</style>
<div class="page">
 <div class="top"><span>Est. 2020 &middot; Seven seasons</span><span>Scorigami Report</span>
  <span>Week %(wk)d &middot; %(yr)d</span></div>
 <div class="mast">The Cool League</div>
 <div class="kick">%(hl)s</div>
 <div class="rule"></div>
 <div class="bar">%(statbar)s</div>
 <div class="cols"><div class="col l">%(left)s</div><div class="col r">%(right)s</div></div>
</div>""" % dict(fonts=fonts_css(), W=W, H=H, PAPER=PAPER, INK=INK, RUST=RUST, MUTED=MUTED,
                 LINE=LINE, wk=week, yr=yr, hl=hl, statbar=statbar,
                 left=''.join(left), right=''.join(right))


TRIM = """() => {
  /* drop whole blocks off the bottom of a column until it fits, never half a
     sentence, and never leave a section heading with nothing under it */
  for (const col of document.querySelectorAll('.col')) {
    let guard = 400;
    while (col.scrollHeight > col.clientHeight && guard--) {
      const kids = [...col.children];
      if (kids.length <= 2) break;
      const last = kids[kids.length - 1];
      const trs = last.tagName === 'TABLE' ? [...last.rows] : [];
      if (trs.length > 4) last.deleteRow(trs.length - 1); else last.remove();
    }
    let last = col.lastElementChild;
    while (last && last.classList.contains('sec')) { last.remove(); last = col.lastElementChild; }
  }
  return [...document.querySelectorAll('.col')].map(c => c.scrollHeight - c.clientHeight);
}"""


def main():
    week = int(sys.argv[1])
    data = json.loads(subprocess.check_output(
        ['node', str(ROOT / 'thecoolleague/tools/dump_issue.js'), str(SITE / 'index.html'), str(week)],
        text=True))
    L = league(week)
    tmp = pathlib.Path('/tmp/pager%d.html' % week)

    import http.server, socketserver, threading, functools
    pub = ROOT / 'thecoolleague/public'
    srv = socketserver.TCPServer(('127.0.0.1', 0), functools.partial(
        http.server.SimpleHTTPRequestHandler, directory=str(pub)))
    srv.allow_reuse_address = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]

    from playwright.sync_api import sync_playwright
    out = SITE / 'news' / ('w%d.webp' % week)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        # the MVP values come from the site's own mvpLadder, never a reimplementation
        lp = b.new_page()
        lp.goto('http://127.0.0.1:%d/' % port, wait_until='networkidle')
        lp.wait_for_timeout(600)
        mvp = lp.evaluate("()=>{const r=mvpLadder(2026,14).rows.slice(0,10);"
                          "return r.map(x=>[x.name, Math.round(x.score*100)/100]);}")
        lp.close()
        html = build_html(week, data, L, mvp)
        tmp.write_text(html, encoding='utf-8')
        pg = b.new_page(viewport={'width': W, 'height': H}, device_scale_factor=1)
        pg.goto('file://' + str(tmp))
        pg.wait_for_timeout(700)
        over = pg.evaluate(TRIM)
        pg.wait_for_timeout(200)
        pg.screenshot(path='/tmp/pager%d.png' % week)
        b.close()
    srv.shutdown()

    from PIL import Image
    Image.open('/tmp/pager%d.png' % week).convert('RGB').save(out, 'WEBP', quality=90, method=6)
    print('%s  %dx%d  %d KB  |  overflow after trim: %s'
          % (out.name, W, H, out.stat().st_size // 1024, over))


if __name__ == '__main__':
    main()
