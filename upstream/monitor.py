"""Read-only scheduled compatibility reports. No recipe execution or remote writes."""
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import urllib.request
import xml.etree.ElementTree as ET

import watch

TARGET = json.loads((watch.ROOT / 'watch-target.json').read_text())
DIGGZ = 'nebulous42069/Omega'
AREAS = {
    'scripts': r'python|\bgil\b|scriptinvok|addons?|callbacks?|abort',
    'startup/exit': r'shutdown|startup|initializ|profiles?|stopping|\bquit\b|services?',
    'Android': r'android|mediacodec|\bjni\b|lifecycle',
    'GUI': r'skins?|widget|guilib|texture',
    'playback': r'playback|player|\bstop\b|resume|seek',
    'concurrency/memory': r'memory|leak|refcount|thread|\block|deadlock|race condition|mutex|lifetime',
}


def stable(api):
    tags = watch.read_official_tags()
    releases = api.pages('/repos/xbmc/xbmc/releases')
    published = {r['tag_name']: r for r in releases}
    report = watch.detect(tags, TARGET, published.get)
    for tag, row in published.items():
        if (watch.stable_version(tag) and not row['draft'] and not row['prerelease']
                and tag not in tags):
            raise RuntimeError('Published stable release missing source tag')
    return {kind: [r for r in report['candidates'] if r['publication'] == kind]
            for kind in ('published_release', 'source_tag_only')}


def tip(api, repo, branch):
    ref = api.request(f'/repos/{repo}/commits/{branch}')['sha']
    watch.require(watch.SHA.fullmatch(ref), 'Unexpected commit')
    return ref


def nightly(api, branch, since):
    head = tip(api, watch.UPSTREAM, branch)
    rows = api.pages(f'/repos/xbmc/xbmc/commits?sha={head}&since={since}')
    hints = {}
    for row in rows:
        sha = row['sha']
        watch.require(watch.SHA.fullmatch(sha), 'Unexpected commit')
        if len(row['parents']) > 1:
            continue
        subject = row['commit']['message'].split('\n', 1)[0]
        areas = [name for name, pattern in AREAS.items() if re.search(pattern, subject, re.I)]
        if areas:
            hints[sha] = {'subject': subject[:180], 'review': areas}
    return dict(tip=head, since=since, commits_including_merges=len(rows), candidates=hints)


def index(ref):
    watch.require(watch.SHA.fullmatch(ref), 'Invalid Diggz revision')
    url = f'https://raw.githubusercontent.com/{DIGGZ}/{ref}/omega/zips/addons.xml'
    # No GitHub credentials, no redirects, no add-on code or URLs from the document.
    with urllib.request.build_opener(watch.NoRedirect).open(url, timeout=35) as response:
        return response.read(4 * 1024 * 1024 + 1)


def catalog(data):
    watch.require(len(data) <= 4 * 1024 * 1024 and b'<!DOCTYPE' not in data.upper()
                  and b'\0' not in data, 'Unsafe Diggz feed')
    root = ET.fromstring(data.decode('utf-8-sig'))
    watch.require(root.tag == 'addons', 'Invalid Diggz root')
    result = {}
    for node in root.findall('addon'):
        name, version = node.attrib['id'], node.attrib['version']
        watch.require(name not in result and re.fullmatch(r'[a-zA-Z0-9._-]{1,160}', name)
                      and re.fullmatch(r'[a-zA-Z0-9._+~-]{1,80}', version), 'Invalid add-on')
        result[name] = (version, hashlib.sha256(ET.tostring(node)).hexdigest())
    watch.require('repository.diggz' in result, 'Missing Diggz repository')
    return result


def diggz(api):
    pin = TARGET['diggz']
    watch.require(pin['repository'] == DIGGZ, 'Unexpected repository')
    old = index(pin['ref'])
    watch.require(hashlib.sha256(old).hexdigest() == pin['index_sha256'], 'Catalogue pin failed')
    head = tip(api, DIGGZ, 'main')
    current = index(head)
    before, after = catalog(old), catalog(current)
    changed = {}
    for name in sorted(before.keys() | after.keys()):
        if before.get(name) != after.get(name):
            changed[name] = [table.get(name, (None,))[0] for table in (before, after)]
    return dict(tip=head, base=pin['ref'], index_sha256=hashlib.sha256(current).hexdigest(),
                changes=changed, total=len(after))


def describe(name, row):
    if 'error' in row:
        return 'UNAVAILABLE (' + row['error'] + ')'
    if name == 'stable':
        return ' / '.join(label + ' ' + (', '.join(r['tag'] for r in rows) or 'none')
                          for label, rows in row.items())
    if name == 'Diggz':
        details = [f"{addon} {a or 'absent'} → {b or 'absent'}" if a != b
                   else addon + ' metadata changed' for addon, (a, b) in row['changes'].items()]
        return row['tip'][:12] + ' · ' + (' / '.join(details[:15]) or 'no catalogue change')
    hints = row['candidates']
    links = [f"[{sha[:9]}](https://github.com/xbmc/xbmc/commit/{sha}) " + ', '.join(v['review'])
             for sha, v in list(hints.items())[:5]]
    return (f"{row['tip'][:12]} · {len(hints)} subject matches in {row['commits_including_merges']} "
            "commits over seven days. " + ' / '.join(links))


def report(api, now, folder):
    since = (now - dt.timedelta(days=7)).strftime('%Y-%m-%dT%H:%M:%SZ')
    folder.mkdir(parents=True, exist_ok=True)
    lines = [f"## Infinity {TARGET['runtime']['version_code']} · development only · {now.date()}",
             'Review candidates only. Compatibility and installed versions require verification.']
    failed = False
    checks = {'stable': lambda: stable(api), 'Piers': lambda: nightly(api, 'Piers', since),
              'master': lambda: nightly(api, 'master', since), 'Diggz': lambda: diggz(api)}
    for name, read in checks.items():
        try:
            row = read()
            message = describe(name, row)
        except Exception as exc:
            failed = True
            row = {'error': type(exc).__name__}
            message = describe(name, row)
        lines.append(f'* **{name}** — {message}')
        payload = dict(target=TARGET, checked_at=now.isoformat(), channel=name, **row)
        (folder / (name + '.json')).write_text(json.dumps(payload, indent=2) + '\n')
    (folder / 'summary.md').write_text('\n'.join(lines) + '\n')
    return failed


if __name__ == '__main__':
    output = Path('watch-output')
    failed = report(watch.API(os.getenv('GH_TOKEN', '')), dt.datetime.now(dt.timezone.utc), output)
    summary = (output / 'summary.md').read_text()
    print(summary)
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as step:
            step.write(summary)
    raise SystemExit(int(failed))
