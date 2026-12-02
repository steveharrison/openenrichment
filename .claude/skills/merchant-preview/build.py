#!/usr/bin/env python3
"""Build the Open Enrichment merchant change page.

Usage: python3 build.py OUT_DIR [--base REF] [--repo PATH]

Compares REF (default HEAD) with the working tree of the repository and writes
OUT_DIR/index.html, OUT_DIR/icons/<region>/<file> and OUT_DIR/icons.json (the
list of icon files to publish beside the page). Uncommitted and untracked files
are included, so a clean tree with --base main shows the whole branch.
"""
import argparse, csv, datetime, io, json, os, re, shutil, subprocess, sys
from collections import Counter

ap = argparse.ArgumentParser()
ap.add_argument('out')
ap.add_argument('--base', default='HEAD')
ap.add_argument('--repo', default=os.getcwd())
args = ap.parse_args()
REPO, OUT, BASE = os.path.abspath(args.repo), os.path.abspath(args.out), args.base
DATA_DIR = 'src/public/data'


def git(*a):
    return subprocess.run(['git', '-C', REPO, *a], capture_output=True, text=True).stdout


def rows(text):
    return list(csv.DictReader(io.StringIO(text))) if text.strip() else []


def read(path):
    full = f'{REPO}/{path}'
    return open(full, encoding='utf-8').read() if os.path.exists(full) else ''


if not os.path.isdir(f'{REPO}/{DATA_DIR}'):
    sys.exit(f'{REPO} is not the openenrichment.org repository (no {DATA_DIR}).')
if os.path.isdir(f'{OUT}/icons'):
    shutil.rmtree(f'{OUT}/icons')
os.makedirs(OUT, exist_ok=True)

cats = {r['id'].lower(): r.get('name', '') for r in rows(read(f'{DATA_DIR}/categories.csv'))}
regions = {}
for r in rows(read(f'{DATA_DIR}/regions.csv')):
    v = list(r.values())
    regions[v[0].lower()] = r.get('name') or v[1]

# Files that differ between BASE and the working tree, plus untracked files
status = [l.split('\t') for l in git('diff', '--name-status', '--no-renames', BASE).splitlines()]
untracked = [l[3:].strip('"') for l in git('status', '--porcelain', '-uall').splitlines() if l.startswith('??')]
new_files = {p for s, p in status if s == 'A'} | set(untracked)
changed = [p for s, p in status] + untracked

ex = lambda s: re.findall(r'`([^`]*)`', s or '')
items, icons, other = [], {}, []
FIELDS = ['name', 'website_url', 'icon_url', 'address', 'latitude', 'longitude', 'category_id', 'parent_id',
          'background_colour', 'colour', 'apple_place_id', 'google_place_id', 'mcc', 'transaction_text_regexp']


def icon_for(region, row, cur, old):
    name = row.get('icon_url') or ''
    inherited = False
    if not name and row.get('parent_id') and row['parent_id'] in cur:
        name = cur[row['parent_id']].get('icon_url') or ''
        inherited = bool(name)
    if not name:
        return None
    for reg in (region, 'global'):
        rel = f'{DATA_DIR}/{reg}/merchant-icons/{name}'
        if os.path.exists(f'{REPO}/{rel}'):
            pub = f'icons/{reg}/{name}'
            os.makedirs(os.path.dirname(f'{OUT}/{pub}'), exist_ok=True)
            shutil.copy(f'{REPO}/{rel}', f'{OUT}/{pub}')
            icons[pub] = 1
            # "New icon": the file is new, or this row did not use it before
            before = (old.get(row['id']) or {}).get('icon_url')
            is_new = rel in new_files or (not inherited and row['id'] in old and before != name)
            return {'src': pub, 'file': name, 'new': is_new, 'inherited': inherited}
    return {'src': None, 'file': name, 'missing': True}


for path in dict.fromkeys(changed):
    # Icon files show beside their merchant; tooling folders such as .claude/ are not merchant data
    if '/merchant-icons/' in path or path.startswith('.'):
        continue
    m = re.match(DATA_DIR + r'/(\w+)/merchants\.csv$', path)
    if not m:
        d = git('diff', '-U0', BASE, '--', path).splitlines()
        if path in untracked:
            d = ['+' + l for l in read(path).splitlines()][:200]
        other.append({'file': path,
                      'added': [l[1:] for l in d if l.startswith('+') and not l.startswith('+++')],
                      'removed': [l[1:] for l in d if l.startswith('-') and not l.startswith('---')]})
        continue
    region = m.group(1)
    old = {r['id']: r for r in rows(git('show', f'{BASE}:{path}'))}
    cur = {r['id']: r for r in rows(read(path))}
    for i in list(cur) + [i for i in old if i not in cur]:
        a, b = old.get(i), cur.get(i)
        if a == b:
            continue
        r = b or a
        kind = 'added' if a is None else 'removed' if b is None else 'changed'
        ea, eb = ex(a and a['transaction_text_examples']), ex(b and b['transaction_text_examples'])
        examples = [{'t': e, 's': 'same' if (kind != 'changed' or e in ea) else 'added'} for e in eb]
        if kind == 'removed':
            examples = [{'t': e, 's': 'same'} for e in ea]
        if kind == 'changed':
            examples += [{'t': e, 's': 'removed'} for e in ea if e not in eb]
        diffs = [{'field': f, 'before': a[f], 'after': b[f]} for f in FIELDS if kind == 'changed' and a[f] != b[f]]
        parent = (cur.get(r['parent_id']) or {}).get('name') if r.get('parent_id') else None
        cat = r['category_id'] or (cur.get(r['parent_id'], {}).get('category_id', '') if r.get('parent_id') else '')
        items.append({'id': i, 'kind': kind, 'region': region, 'regionName': regions.get(region, region.upper()),
                      'name': r['name'], 'website': r['website_url'], 'address': r['address'],
                      'lat': r['latitude'], 'lng': r['longitude'], 'category': cats.get(cat.lower(), ''),
                      'parent': parent, 'bg': r['background_colour'], 'colour': r['colour'], 'mcc': r['mcc'],
                      'apple': r['apple_place_id'], 'google': r['google_place_id'],
                      'regexp': r['transaction_text_regexp'], 'examples': examples, 'diffs': diffs,
                      'icon': icon_for(region, r, cur, old)})

data = {'items': items, 'other': other, 'base': BASE,
        'head': git('log', '-1', '--format=%h %s', BASE).strip(),
        'branch': git('branch', '--show-current').strip() or git('log', '-1', '--format=%h').strip(),
        'dirty': bool(git('status', '--porcelain').strip()),
        'date': datetime.date.today().isoformat()}
tpl = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'template.html'), encoding='utf-8').read()
with open(f'{OUT}/index.html', 'w', encoding='utf-8') as f:
    f.write(tpl.replace('/*DATA*/null', json.dumps(data, ensure_ascii=False).replace('</', '<\\/')))
json.dump(sorted(icons), open(f'{OUT}/icons.json', 'w'))

kinds = Counter(x['kind'] for x in items)
print(f"{OUT}/index.html")
print(f"merchants: {kinds.get('added', 0)} new, {kinds.get('changed', 0)} changed, {kinds.get('removed', 0)} removed; "
      f"icon files: {len(icons)}; other files: {len(other)}")
no_icon = [x['name'] for x in items if not x['icon'] or not x['icon'].get('src')]
if no_icon:
    print('no icon:', ', '.join(no_icon))
if not items and not other:
    print('No merchant changes found against', BASE)
