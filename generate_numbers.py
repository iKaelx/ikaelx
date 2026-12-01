#!/usr/bin/env python3
"""Builds numbers.svg (stats tiles, contribution heatmap, language bar) from the
GitHub API. No third-party services, no dependencies beyond the standard library.

Usage:
  GH_TOKEN=... GH_USER=iKaelx python3 generate_numbers.py          # real data
  python3 generate_numbers.py --placeholder                         # dashes, no network
  python3 generate_numbers.py --demo                                # fake data, design preview
"""
import html, json, os, random, sys, urllib.request
from datetime import date, timedelta

BG = '#0a0a0f'; AMB = '#f5b942'; TEAL = '#5eead4'; INK = '#e8e4da'
MUTE = '#8a8a99'; LINE = '#22222e'; TILE = '#0f0f17'
MONO = "'SF Mono','JetBrains Mono',Menlo,Consolas,'DejaVu Sans Mono',monospace"
SANS = "'Segoe UI','Helvetica Neue',Helvetica,Arial,sans-serif"
RAMP = ['#15151e', '#3d2f10', '#7a5a1a', '#c48f2a', AMB]
OUT = os.environ.get('OUT_FILE', 'numbers.svg')

QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    repositories(ownerAffiliations: OWNER, isFork: false, first: 100, orderBy: {field: STARGAZERS, direction: DESC}) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { contributionCount date weekday } }
      }
    }
  }
}
"""


def fetch(login, token):
    req = urllib.request.Request(
        'https://api.github.com/graphql',
        data=json.dumps({'query': QUERY, 'variables': {'login': login}}).encode(),
        headers={'Authorization': f'bearer {token}', 'User-Agent': 'numbers-svg'})
    with urllib.request.urlopen(req, timeout=60) as r:
        payload = json.load(r)
    if 'errors' in payload or not payload.get('data', {}).get('user'):
        raise SystemExit(f'GitHub API error: {payload.get("errors") or payload}')
    u = payload['data']['user']
    weeks = u['contributionsCollection']['contributionCalendar']['weeks']
    days = [d for w in weeks for d in w['contributionDays']]
    langs = {}
    for repo in u['repositories']['nodes']:
        for e in repo['languages']['edges']:
            n = e['node']
            cur = langs.setdefault(n['name'], [0, n['color'] or MUTE])
            cur[0] += e['size']
    return {
        'followers': u['followers']['totalCount'],
        'repos': u['repositories']['totalCount'],
        'stars': sum(r['stargazerCount'] for r in u['repositories']['nodes']),
        'total': u['contributionsCollection']['contributionCalendar']['totalContributions'],
        'days': days,
        'langs': langs,
    }


def demo():
    random.seed(4)
    start = date.today() - timedelta(days=364)
    start -= timedelta(days=(start.weekday() + 1) % 7)  # back to Sunday
    days = []
    d = start
    while d <= date.today():
        c = 0 if random.random() < .32 else int(random.expovariate(.45))
        days.append({'contributionCount': c, 'date': d.isoformat(), 'weekday': (d.weekday() + 1) % 7})
        d += timedelta(days=1)
    return {'followers': 42, 'repos': 18, 'stars': 67, 'total': sum(x['contributionCount'] for x in days),
            'days': days, 'langs': {'Python': [620, '#3572A5'], 'Jupyter Notebook': [340, '#DA5B0B'],
            'Go': [150, '#00ADD8'], 'JavaScript': [90, '#f1e05a'], 'HTML': [60, '#e34c26'], 'C': [40, '#555555']}}


def streaks(days):
    counts = [d['contributionCount'] for d in sorted(days, key=lambda d: d['date'])]
    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)
    trail = counts[:-1] if counts and counts[-1] == 0 else counts  # today may not be over yet
    cur = 0
    for c in reversed(trail):
        if not c:
            break
        cur += 1
    return cur, longest


def esc(s):
    return html.escape(str(s))


def build(data):
    W, H, PAD = 1000, 436, 24
    ph = data is None
    if ph:
        vals = ['—'] * 5
        subs = ['updating soon', '', '', '', '']
        days, langs, total = [], {}, None
    else:
        cur, longest = streaks(data['days'])
        vals = [f"{data['total']:,}", data['repos'], data['stars'], data['followers'], cur]
        subs = ['last 12 months', 'public, original', 'earned on repos', 'on GitHub', f'longest: {longest} days']
        days, langs, total = data['days'], data['langs'], data['total']
    labels = ['CONTRIBUTIONS', 'REPOSITORIES', 'STARS', 'FOLLOWERS', 'CURRENT STREAK']
    gap = 12; tw = (W - 2 * PAD - 4 * gap) / 5

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
           f'<defs><clipPath id="barclip"><rect x="{PAD}" y="338" height="10" rx="5" width="0">'
           f'<animate attributeName="width" from="0" to="{W-2*PAD}" dur="1.4s" begin=".6s" fill="freeze" calcMode="spline" keySplines=".3 0 .2 1" keyTimes="0;1"/></rect></clipPath></defs>',
           f'<rect width="{W}" height="{H}" rx="18" fill="{BG}"/>']

    for i in range(5):
        x = PAD + i * (tw + gap)
        out.append(f'<g opacity="0"><animate attributeName="opacity" from="0" to="1" dur=".6s" begin="{.1+i*.12:.2f}s" fill="freeze"/>'
                   f'<animateTransform attributeName="transform" type="translate" from="0 10" to="0 0" dur=".6s" begin="{.1+i*.12:.2f}s" fill="freeze"/>'
                   f'<rect x="{x:.1f}" y="{PAD}" width="{tw:.1f}" height="100" rx="12" fill="{TILE}" stroke="{LINE}"/>'
                   f'<text x="{x+16:.1f}" y="{PAD+28}" font-family="{MONO}" font-size="11" letter-spacing="1" fill="{MUTE}">{labels[i]}</text>'
                   f'<text x="{x+16:.1f}" y="{PAD+68}" font-family="{SANS}" font-size="34" font-weight="800" letter-spacing="-1" fill="{AMB if i == 4 else INK}">{esc(vals[i])}</text>'
                   f'<text x="{x+16:.1f}" y="{PAD+88}" font-family="{MONO}" font-size="11" fill="{MUTE}">{esc(subs[i])}</text></g>')

    out.append(f'<text x="{PAD}" y="164" font-family="{MONO}" font-size="12" fill="{AMB}">// activity</text>')
    if days:
        nz = sorted(d['contributionCount'] for d in days if d['contributionCount'])
        q = [nz[int(len(nz) * f)] for f in (.25, .5, .75)] if nz else [1, 2, 3]
        def level(c):
            if c == 0: return 0
            return 1 + sum(c > t for t in q)
        # group into week columns by weekday == 0 (Sunday) starting a new column
        cols = []
        for d in sorted(days, key=lambda d: d['date']):
            if not cols or d['weekday'] == 0:
                cols.append([])
            cols[-1].append(d)
        cell, pitch = 14, 17
        x0, y0 = PAD, 176
        for ci, col in enumerate(cols):
            out.append(f'<g opacity="0"><animate attributeName="opacity" from="0" to="1" dur=".4s" begin="{.4+ci*.018:.3f}s" fill="freeze"/>')
            for d in col:
                out.append(f'<rect x="{x0+ci*pitch}" y="{y0+d["weekday"]*pitch}" width="{cell}" height="{cell}" rx="3.5" fill="{RAMP[level(d["contributionCount"])]}"/>')
            out.append('</g>')
        out.append(f'<text x="{W-PAD}" y="164" text-anchor="end" font-family="{MONO}" font-size="12" fill="{MUTE}">{total:,} contributions</text>')
        out.append(f'<g font-family="{MONO}" font-size="11" fill="{MUTE}"><text x="{W-PAD-148}" y="305" text-anchor="end">less</text>')
        for i, c in enumerate(RAMP):
            out.append(f'<rect x="{W-PAD-138+i*17}" y="294" width="12" height="12" rx="3" fill="{c}"/>')
        out.append(f'<text x="{W-PAD-48}" y="305">more</text></g>')
    else:
        out.append(f'<text x="{PAD}" y="236" font-family="{MONO}" font-size="13" fill="{MUTE}">your contribution map appears after the first update</text>')

    out.append(f'<text x="{PAD}" y="328" font-family="{MONO}" font-size="12" fill="{AMB}">// languages</text>')
    out.append(f'<rect x="{PAD}" y="338" width="{W-2*PAD}" height="10" rx="5" fill="#15151e"/>')
    if langs:
        top = sorted(langs.items(), key=lambda kv: -kv[1][0])
        tot = sum(v[0] for _, v in top) or 1
        shown, rest = top[:6], sum(v[0] for _, v in top[6:])
        items = [(n, v[0], v[1]) for n, v in shown] + ([('Other', rest, MUTE)] if rest else [])
        bar = [f'<g clip-path="url(#barclip)">']
        x = float(PAD)
        full = W - 2 * PAD
        for n, size, col in items:
            w = full * size / tot
            bar.append(f'<rect x="{x:.2f}" y="338" width="{max(w-2,1):.2f}" height="10" fill="{col}"/>')
            x += w
        bar.append('</g>')
        out += bar
        for i, (n, size, col) in enumerate(items):
            lx = PAD + (i % 3) * 320; ly = 382 + (i // 3) * 30
            out.append(f'<circle cx="{lx+6}" cy="{ly-4}" r="5" fill="{col}"/>'
                       f'<text x="{lx+20}" y="{ly}" font-family="{MONO}" font-size="13" fill="{INK}">{esc(n)}</text>'
                       f'<text x="{lx+20+len(n)*8+8}" y="{ly}" font-family="{MONO}" font-size="13" fill="{MUTE}">{100*size/tot:.1f}%</text>')
    out.append(f'<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="18" fill="none" stroke="{LINE}"/></svg>')
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + '\n'.join(out)


if __name__ == '__main__':
    if '--placeholder' in sys.argv:
        data = None
    elif '--demo' in sys.argv:
        data = demo()
    else:
        token, user = os.environ.get('GH_TOKEN'), os.environ.get('GH_USER', 'iKaelx')
        if not token:
            raise SystemExit('GH_TOKEN is not set')
        data = fetch(user, token)
    open(OUT, 'w', encoding='utf-8').write(build(data))
    print('wrote', OUT)

# first run triggered by push
