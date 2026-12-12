"""Reproduce 520 add-on registration on isolated SQLite memory. No user data."""
import ast
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

from diggz.skin import APK_SHA
from native.stage import MAP

FEED = 'plugin.infinity.latestreleases'
OBSERVED = (FEED, 'script.kodihealthcenter', 'service.infinity.compat',
            'script.infinity.audiopolicy', 'service.infinity.refresh', 'script.infinity.live')
CONTROL = 'script.infinity.commandcenter'


def checked_source(root, mapping):
    raw = mapping.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == MAP
    key = 'xbmc/addons/AddonDatabase.cpp'
    source = (root / key).read_bytes()
    assert hashlib.sha256(source).hexdigest() == json.loads(raw)[key]
    text = source.decode()
    schema = re.search(r'm_pDS->exec\(("CREATE TABLE installed .*?)\);', text, re.S)
    assert schema
    ddl = ast.literal_eval('(' + schema[1] + ')')
    sync = text.split('void CAddonDatabase::SyncInstalled(', 1)[1]
    insert = sync.split('    BeginTransaction();', 1)[1].split('    for (const auto& id : removed)', 1)[0]
    updates = sync[sync.index('    for (const auto& id : system)'):sync.index('    CommitTransaction();')]
    return ddl, insert + updates


def registration_sql(fragment):
    # Compile the original registration loops. Capture statements with fixed test IDs.
    driver = r"""
#include <cassert>
#include <cstdio>
#include <iostream>
#include <set>
#include <string>
using Ids = std::set<std::string>;
constexpr char ORIGIN_SYSTEM[] = "system-test";
struct Capture {
  void exec(const std::string& statement) { std::cout << statement << "\n"; }
};
template<class... Args> std::string PrepareSQL(const char* format, Args... args) {
  char buf[512];
  auto n = std::snprintf(buf, sizeof(buf), format, args...);
  assert(n > 0 && static_cast<unsigned>(n) < sizeof(buf));
  return buf;
}
int main(int argc, char** argv) {
  assert(argc==4);
  std::string id=argv[1], mode=argv[2], now="fixture";
  Ids added, system, optional;
  if (std::string(argv[3])=="new") added.insert(id);
  if (mode=="system") system.insert(id);
  if (mode=="optional") optional.insert(id);
  Capture sink;
  auto* m_pDS=&sink;
"""
    return driver + fragment + '\n}\n'


def check(apk, root, mapping):
    assert hashlib.sha256(apk.read_bytes()).hexdigest() == APK_SHA
    with zipfile.ZipFile(apk) as z:
        manifest = ET.fromstring(z.read('assets/system/addon-manifest.xml'))
        ids = {e.text: 'optional' if e.get('optional') == 'true' else 'system'
               for e in manifest.findall('addon')}
        for name in (*OBSERVED, CONTROL):
            member = ET.fromstring(z.read('assets/addons/' + name + '/addon.xml'))
            assert member.get('id') == name
        assert ids[CONTROL] == 'system' and not set(OBSERVED).intersection(ids)
        xml = z.read('assets/addons/skin.infinity.diggz/unified/Includes_InfinityHomeUnified.xml')
        assert all(b'plugin://plugin.infinity.latestreleases/?action=feed&amp;section=' + name in xml
                   for name in (b'movies', b'tvshows'))
    ddl, source = checked_source(root, mapping)
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / 'sync'
        subprocess.run(['c++', '-std=c++17', '-x', 'c++', '-', '-o', str(exe)],
                       input=registration_sql(source), check=True, text=True)

        def run(name, mode, existing=None):
            db = sqlite3.connect(':memory:')
            try:
                db.execute(ddl)
                if existing is not None:
                    db.execute('INSERT INTO installed(addonID,enabled,disabledReason) VALUES(?,?,?)',
                               (name, *existing))
                sql = subprocess.check_output([str(exe), name, mode,
                                               'new' if existing is None else 'existing'], text=True)
                for row in sql.splitlines():
                    db.execute(row)
                return db.execute('SELECT enabled,disabledReason,origin FROM installed').fetchone()
            finally:
                db.close()

        assert run(CONTROL, ids[CONTROL]) == (1, 0, 'system-test')
        for name in OBSERVED:
            assert run(name, ids.get(name, 'unlisted')) == (0, 0, '')
        print('PASS signed manifest, feed bindings, six unlisted defaults and required control')
        assert run(FEED, 'optional') == (1, 0, 'system-test')
        assert run(FEED, 'system') == (1, 0, 'system-test')
        for existing in [(1, 0), (0, 0), (0, 1), (0, 2), (0, 3)]:
            assert run(FEED, 'unlisted', existing) == (*existing, '')
            assert run(FEED, 'optional', existing) == (*existing, 'system-test')
            assert run(FEED, 'system', existing) == (1, existing[1], 'system-test')
        print('PASS optional leaves disabled rows disabled, mandatory overrides explicit choices')


if __name__ == '__main__':
    check(*map(Path, sys.argv[1:]))
