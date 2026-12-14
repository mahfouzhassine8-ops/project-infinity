"""Pinned handler slices only. No add-on imports, real profiles, HTTP, playback or account use."""
import ast
import sqlite3
from test_search import (ABS, OTAKU, TOONS, QUERY, Host, NS, Path, noop, sources,
                         sys, tempfile, url)


def selected(file, names, env, owner=None):
    # sources() checks every input digest before selecting code. Only the named
    # routes run, with isolated dependencies in place of Kodi and remote services.
    tree = ast.parse(file.read_bytes())
    if owner:
        tree = next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name==owner)
    parts = []
    for node in tree.body:
        if isinstance(node,(ast.ClassDef,ast.FunctionDef)) and node.name in names:
            parts.append(node)
        elif isinstance(node,ast.Assign) and getattr(node.targets[0],'id',None) in names:
            parts.append(node)
    assert len(parts)==len(names)
    exec(compile(ast.Module(parts,[]),str(file),'exec'),env)


def otaku(path,root):
    calls=[]
    env=dict(ADDON_ID=OTAKU,ROUTES=[],parse=url,
             control=NS(getStr=lambda _: 'anilist', draw_items=noop,schedule_next_page_prefetch=noop),
             BROWSER=NS(get_search=lambda *xs:calls.append(xs)))
    selected(root/'resources/lib/ui/control.py',{'addon_url','get_plugin_url','get_plugin_params'},env)
    selected(root/'resources/lib/ui/router.py',{'Route','multi_route','router_process'},env)
    selected(root/'resources/lib/Main.py',{'_MAL_OTAKU_APIS','_SEARCH_ROUTE_META','_SEARCH_WILDCARD_ROUTES',
                                          'get_search_config','SEARCH'},env)
    target,_,params=path.partition('?')
    env['plugin_url']=env['get_plugin_url'](target)
    env['router_process'](env['plugin_url'],env['get_plugin_params'](params))
    return calls


def toons(path,root):
    calls=[]
    env=dict(urllib_parse=url,sys=NS(argv=[None,None,'?'+url.urlsplit(path).query]),
             ADDON=NS(getSetting=lambda _: '',setSetting=noop),actionCatalogSection=calls.append)
    selected(root/'lib/plugin.py',{'main','actionSearchMenu'},env)
    env['main']()
    return [(row['query'],row['searchType']) for row in calls]


def absolution(path,root,db):
    calls=[]
    ui=NS(addDirectoryItem=lambda *args,**kw:calls.append(args[1]),endDirectory=noop)
    env=dict(database=NS(connect=lambda _:db),navigator=NS(navigator=lambda:ui),
             control=NS(searchFile=None,idle=noop),urllib_parse=url,parse_qsl=url.parse_qsl)
    modules=NS()
    for cls in ('movies','tvshows'):
        instance=NS(get=calls.append,search_link='https://fixture.invalid/?q='+('%s' if cls=='tvshows' else ''))
        methods=dict(env)
        selected(root/('resources/lib/indexers/'+cls+'.py'),{'search','search_term'},methods,owner=cls)
        instance.search=methods['search'].__get__(instance)
        instance.search_term=methods['search_term'].__get__(instance)
        setattr(modules,cls,NS(**{cls:lambda item=instance:item}))
    def substitute(name,*args):
        assert name=='resources.lib.indexers'
        return modules
    env['__builtins__']={'dict':dict,'int':int,'__import__':substitute}
    selected(root/'resources/lib/modules/router.py',{'routing'},env)
    env['routing']('?'+url.urlsplit(path).query)
    return calls


def exercise(host):
    import infinity_search as sr
    db=sqlite3.connect(':memory:')
    try:
        for media,table,fmt,prefix,kind in [('movie','movies','MOVIE','search_movie','movies'),
                                           ('tv','tvshow','TV','search_tv_show','series')]:
            host.events.clear()
            sr.search_all(123,media,QUERY)
            menu,term,anime,cartoon=host.events
            assert otaku(anime,host.roots[OTAKU])==[(QUERY,1,fmt,prefix)]
            assert toons(cartoon,host.roots[TOONS])==[(QUERY,kind)]
            try:
                absolution(term,host.roots[ABS],db)
            except sqlite3.OperationalError as err:
                assert str(err)=='no such table: '+table
            else:
                raise AssertionError('expected direct term to fail on a cold category')
            assert absolution(menu,host.roots[ABS],db)==[media+'Searchnew']
            for attempt in range(2):
                destination,=absolution(term,host.roots[ABS],db)
                assert url.parse_qs(url.urlsplit(destination).query)=={'q':[QUERY.lower()]}
            assert db.execute('SELECT term FROM '+table).fetchall()==[(QUERY.lower(),)]
            assert not db.in_transaction
            print('PASS',media,'Otaku browser, WatchNixtoons2 catalog, Absolution first use and repeated term')
        provider,=sr.providers('anime',True,OTAKU)[0]
        assert otaku(sr.route(provider,QUERY),host.roots[OTAKU])==[(QUERY,1,'','search_anime')]
        print('PASS Otaku anime category')
    finally:
        db.close()


if __name__=='__main__':
    assert __debug__
    with tempfile.TemporaryDirectory() as temp:
        work=Path(temp)/'cc'
        fixtures=Path(sys.argv[2]).resolve()
        sources(Path(sys.argv[1]),fixtures,work)
        exercise(Host(work,fixtures))
