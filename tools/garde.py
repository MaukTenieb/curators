#!/usr/bin/env python3
"""The clerk of the watch: takes the five files the harvest job may produce, checks each one, and writes them into the repo.

python3 -I tools/garde.py <harvest folder> <repo root>

The harvest job (tools/veille.py, then Claude Code) works with every tool and zero write right on the repo.
This program applies the law of veille/PROMPT.md (« Law of the watch ») before anything reaches main:
- the five files below come in; everything else the harvest produced stays out;
- a file that fails to parse keeps its previous version;
- every link is an http(s) address; a link of another kind becomes an empty field;
- self_ids.json holds YouTube ids only (11 signs);
- texts keep a reasonable length; zero HTML tag in an entry.
Each correction goes into the report (stdout and the GitHub job summary).
"""
import json, os, re, sys

SRC, DST = sys.argv[1], sys.argv[2]
FILES = ['data/catalogue.json', 'data/veille.json', 'data/rym.json', 'data/derniere-veille.md', 'tools/self_ids.json']
LINKS = ('src', 'yt', 'bc', 'sp')
TEXTS = {'c': 8, 'type': 60, 'title': 400, 'meta': 2000, 'artist': 300, 'key': 400, 'fam': 60, 'ytvia': 400, 'added': 10, 'rymArtist': 300}
HTTP = re.compile(r'^https?://[^\s<>"`]+$')
TAG = re.compile(r'<[^>]*>')
YTID = re.compile(r'^[\w-]{11}$')
report = []


def note(s):
    report.append(s)
    print(s)


def link(entry, key, where):
    v = entry.get(key)
    if v in (None, '') or (isinstance(v, str) and HTTP.match(v)):
        return
    note(f'- {where}: `{key}` cleared (« {str(v)[:80]} » is no http(s) link)')
    entry[key] = ''


def catalogue(data):
    if not isinstance(data, list):
        raise ValueError('catalogue: an array is expected')
    out = []
    for i, e in enumerate(data):
        if not isinstance(e, dict):
            note(f'- catalogue #{i}: dropped (no object)')
            continue
        where = f"catalogue « {str(e.get('title', ''))[:60]} »"
        for k in LINKS:
            link(e, k, where)
        if isinstance(e.get('rym'), dict):
            link(e['rym'], 'url', where + ' rym')
        for k, n in TEXTS.items():
            v = e.get(k)
            if isinstance(v, str):
                w = TAG.sub('', v)[:n]
                if w != v:
                    note(f'- {where}: `{k}` trimmed (tag or length)')
                    e[k] = w
        out.append(e)
    return out


def self_ids(data):
    if not isinstance(data, list):
        raise ValueError('self_ids: an array is expected')
    keep = [x for x in data if isinstance(x, str) and YTID.match(x)]
    if len(keep) != len(data):
        note(f'- self_ids: {len(data) - len(keep)} values set aside (no YouTube id)')
    return sorted(set(keep))


def markdown(text):
    lines = []
    for ln in text.splitlines():
        clean = TAG.sub('', ln)
        for u in re.findall(r'[a-z][a-z0-9+.-]*:[^\s)>\]]+', clean, re.I):
            if not HTTP.match(u) and not u.lower().startswith(('http:', 'https:')) and re.match(r'^(javascript|data|vbscript|file):', u, re.I):
                clean = clean.replace(u, '')
                note(f'- derniere-veille.md: link « {u[:60]} » taken out')
        lines.append(clean)
    return '\n'.join(lines) + '\n'


for rel in FILES:
    src, dst = os.path.join(SRC, rel), os.path.join(DST, rel)
    if not os.path.isfile(src):
        continue
    try:
        if rel.endswith('.md'):
            body = markdown(open(src, encoding='utf-8').read())
        else:
            data = json.load(open(src, encoding='utf-8'))
            if rel == 'data/catalogue.json':
                data = catalogue(data)
            elif rel == 'tools/self_ids.json':
                data = self_ids(data)
            elif not isinstance(data, (dict, list)):
                raise ValueError('object or array expected')
            body = json.dumps(data, ensure_ascii=False)
    except Exception as e:
        note(f'- {rel}: previous version kept ({e})')
        continue
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, 'w', encoding='utf-8') as f:
        f.write(body)

head = '## Clerk of the watch\n\n' + ('\n'.join(report) if report else 'Five files checked: zero correction.') + '\n'
print(head if not report else '')
if os.environ.get('GITHUB_STEP_SUMMARY'):
    with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as f:
        f.write(head)
