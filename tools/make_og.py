#!/usr/bin/env python3
"""Build public/og.png, the weekly share card.

Rebuilt after the original generator was lost; the layout is measured off
the Week 14 card so the series stays consistent. Reads the headline, deck
and week straight out of site/index.html's ISSUE, and the three counters
out of site/archive.json, so the card can never disagree with the page.
"""
import json, re, sys, os
from PIL import Image, ImageDraw, ImageFont

SRC   = 'site/index.html'
ARCH  = 'site/archive.json'
OUT   = 'thecoolleague/public/og.png'
FONTS = 'ogfonts/ttf'
W, H  = 1200, 630
SPLIT = 772                      # cream panel ends, photo begins
MARGIN = 58
BG     = (241, 236, 232)
INK    = (29, 23, 21)
MUTED  = (104, 98, 93)
ACCENT = (156, 50, 24)
STAT_X = (58, 173, 313)

def font(name, size):
    return ImageFont.truetype(os.path.join(FONTS, name + '.ttf'), size)

DISP  = lambda s: font('barlow-condensed-latin-700-normal', s)
DISP6 = lambda s: font('barlow-condensed-latin-600-normal', s)
SERIF = lambda s: font('newsreader-latin-400-normal', s)

def jstr(src, key):
    i = src.index('const ISSUE=')
    m = re.search(r"\b%s:'((?:[^'\\]|\\.)*)'" % key, src[i:i + 60000])
    if not m: sys.exit('make_og: ISSUE.%s not found' % key)
    out = re.sub(r'\\u([0-9a-fA-F]{4})', lambda g: chr(int(g.group(1), 16)), m.group(1))
    return out.replace("\\'", "'").replace('\\"', '"')

def jnum(src, key):
    i = src.index('const ISSUE=')
    return int(re.search(r'\b%s:(\d+)' % key, src[i:i + 60000]).group(1))

def counters(week):
    """New squares this week, squares claimed, games counted - consolation excluded."""
    d = json.load(open(ARCH, encoding='utf-8'))
    CON = d['brackets'].index('Consolation')
    R = lambda x: int(x + 0.5 + 1e-9)
    by = {}
    for r in d['tw']:
        if r[2] == CON: continue
        by.setdefault((r[0], r[1], tuple(sorted((r[3], r[4])))), []).append(r)
    seen, fresh, games = set(), 0, 0
    for k in sorted(by, key=lambda k: (k[0], k[1])):
        rows = by[k]
        if len(rows) != 2: continue
        games += 1
        hi, lo = sorted((rows[0][6], rows[1][6]), reverse=True)
        sq = (R(hi), R(lo))
        if k[1] == week and k[0] == max(r[0] for r in d['tw']):
            if sq not in seen: fresh += 1
        seen.add(sq)
    return fresh, len(seen), games

def wrap(draw, text, fnt, width):
    words, lines, cur = text.split(), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if draw.textlength(t, font=fnt) <= width: cur = t
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines

def build(hero, FOCUS=0.5):
    src = open(SRC, encoding='utf-8').read()
    head, deck = jstr(src, 'head'), jstr(src, 'deck')
    wk, yr = jnum(src, 'wk'), jnum(src, 'yr')
    fresh, claimed, games = counters(wk)

    im = Image.new('RGB', (W, H), BG)

    ph = Image.open(hero).convert('RGB')
    pw = W - SPLIT
    sc = max(pw / ph.width, H / ph.height)
    ph = ph.resize((max(pw, int(ph.width * sc)), max(H, int(ph.height * sc))), Image.LANCZOS)
    # Horizontal focus for the card's tall, narrow crop. The page hero's own
    # focus is for a wide box and does not transfer, so it is passed in.
    fx = FOCUS
    left = int(round((ph.width - pw) * fx))
    left = max(0, min(ph.width - pw, left))
    im.paste(ph.crop((left, 0, left + pw, H)), (SPLIT, 0))

    d = ImageDraw.Draw(im)
    logo = Image.open('thecoolleague/public/logo-64.png').convert('RGBA').resize((40, 40), Image.LANCZOS)
    im.paste(logo, (MARGIN, 54), logo)

    kick = 'SCORIGAMI REPORT \u00b7 WEEK %d \u00b7 %d' % (wk, yr)
    f = DISP6(21); x = MARGIN + 52
    for ch in kick:                       # letterspacing
        d.text((x, 62), ch, font=f, fill=ACCENT); x += d.textlength(ch, font=f) + 2.6

    # the headline must stay inside the text panel: shrink a little, then wrap
    HEADW = 700
    def head_layout(text):
        up = text.upper()
        for size in range(93, 73, -1):
            if d.textlength(up, font=DISP(size)) <= HEADW:
                return [up], size, 157
        words, best = up.split(), None
        for i in range(1, len(words)):
            a, b = ' '.join(words[:i]), ' '.join(words[i:])
            for size in range(80, 44, -1):
                f = DISP(size)
                wa, wb = d.textlength(a, font=f), d.textlength(b, font=f)
                if max(wa, wb) <= HEADW:
                    # biggest type wins; on a tie take the evenest break
                    key = (size, -abs(wa - wb))
                    if best is None or key > best[0]:
                        best = (key, [a, b], size)
                    break
        _, lines, size = best
        return lines, size, 157 - int(size * 0.80)

    hlines, hsize, hy = head_layout(head)
    hf = DISP(hsize)
    for i, ln in enumerate(hlines):
        d.text((MARGIN - 4, hy + i * hsize * 0.80), ln, font=hf, fill=INK)

    sf = SERIF(25)
    for i, ln in enumerate(wrap(d, deck, sf, 625)[:7]):
        d.text((MARGIN, 275 + i * 28.3), ln, font=sf, fill=MUTED)

    d.rectangle([MARGIN, 524, 735, 525], fill=INK)

    nf, lf = DISP(30), DISP6(13)
    for x0, num, lab in zip(STAT_X, (fresh, claimed, games),
                            ('NEW SQUARES', 'SQUARES CLAIMED', 'GAMES COUNTED')):
        d.text((x0, 534), str(num), font=nf, fill=INK)
        x = x0
        for ch in lab:
            d.text((x, 571), ch, font=lf, fill=MUTED); x += d.textlength(ch, font=lf) + 1.4

    im.save(OUT, 'PNG', optimize=False)
    print('og.png  week %d  "%s"  |  %d new, %d claimed, %d games' % (wk, head, fresh, claimed, games))

if __name__ == '__main__':
    build(sys.argv[1] if len(sys.argv) > 1 else 'site/news/w15-hero.webp',
          float(sys.argv[2]) if len(sys.argv) > 2 else 0.5)
