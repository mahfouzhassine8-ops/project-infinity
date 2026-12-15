"""The two pinned source checks and exact directory request predicate in signed 537."""
import hashlib, json, sys, tempfile, subprocess
from pathlib import Path
loc=Path(__file__).resolve().parent
tree=Path(sys.argv[1])/'xbmc'
addon=Path(sys.argv[2])/'assets/addons/plugin.infinity.latestreleases'
hashes=[hashlib.sha256(p.read_bytes()).hexdigest() for p in [loc/'latest/addon.xml',loc/'latest/default.py',addon/'identity.py']]
menu=(tree/'guilib/GUIBaseContainer.cpp').read_text()
mgr=(tree/'addons/AddonManager.cpp').read_text()
assert all(x in menu for x in hashes)
assert hashlib.sha256(''.join(hashes).encode()).hexdigest() in mgr
assert '"plugin.infinity.latestreleases", "0.1.2"' in mgr
directory=(tree/'guilib/listproviders/DirectoryProvider.cpp').read_text()
part=directory[directory.index('static bool InfinityHomeReleases'):].split('\n}',1)[0]+'\n}'
assert 'm_sort.sortBy == SortByNone && InfinityHomeReleases(m_parentID, m_limit, m_url)' in directory
assert 'requestUrl += "&infinity_home=20";' in directory and 'CFileItem item(m_url, true)' in directory
assert 'completed->GetUrl() != m_currentUrl' in directory
fixture=r'''
int main(){
 const std::string p="plugin://plugin.infinity.latestreleases/?action=feed&section=";
 for (auto name : {"movies","tvshows"}) {
   const auto url=p+name;
   assert(InfinityHomeReleases(10000,20,url));
   assert(InfinityHomeReleases(10000,20,url+"&reload=123"));
   assert(InfinityHomeReleases(10000,20,url+"&reload="));
   assert(!InfinityHomeReleases(10000,20,url+"Extra"));
   assert(!InfinityHomeReleases(10000,20,url+"&reload=42&another=x"));
   assert(!InfinityHomeReleases(10000,0,url));
   assert(!InfinityHomeReleases(10025,20,url));
   assert(!InfinityHomeReleases(10000,20,"x"+url));
 }
 assert(!InfinityHomeReleases(10000,20,"plugin://plugin.video.umbrella/?action=movies"));
 assert(!InfinityHomeReleases(10000,20,"plugin://plugin.infinity.latestreleases/?action=open&section=movies"));
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe=Path(tmp)/'home'
    subprocess.run(['g++','-std=c++17','-x','c++','-','-o',exe],check=True,input=('#include<string>\n#include<cassert>\nconstexpr int WINDOW_HOME=10000;\n'+part+fixture).encode())
    subprocess.run([exe],check=True)
print('Native Home predicate, sorting, More URL, stale completion guard and exact source pins verified.')
