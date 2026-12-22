#!/usr/bin/env python3
"""List archive players with no PMETA college entry.

Run after every import. A debut needs a college added to PMETA, newest
school first; an ESPN rename needs an ALIAS instead, not a new player.
D/ST units are expected to have no entry and are not reported.
"""
import json, re, sys
players = set(json.load(open('site/archive.json', encoding='utf-8'))['players'])
src = open('site/index.html', encoding='utf-8').read()
blk = src[src.index('/*PMETA*/'):src.index('/*/PMETA*/')]
have = set(re.findall(r'"([^"]+)":\{', blk))
missing = sorted(p for p in players - have if not p.endswith('D/ST'))
if missing:
    print('%d player(s) with no college:' % len(missing))
    for m in missing:
        print('   ' + m)
    sys.exit(1)
print('every player has a college (%d in PMETA, %d in the archive)' % (len(have), len(players)))
