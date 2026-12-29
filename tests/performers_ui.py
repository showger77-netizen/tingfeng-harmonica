"""Browse catalog performer credits in an isolated browser and open every matched shelf."""
from catalog_manifest import verify_catalog
from browser_lab import lab,OUT

with lab(1366,850) as p:
    click,js,wait=p.click,p.evaluate,p.wait_for_function
    p.set_default_timeout(12000)
    for query,target in [('空から降ってきた少女','sky'),('Joe Hisaishi The Girl Who Fell From the Sky','sky'),('宫崎骏 天空之城','sky'),('井上あずみ 君をのせて','sky'),('いつもなんどでも 木村弓','always'),
                         ('Charlie Puth See You Again','song-see-you-again'),('Carrying You','sky'),
                         ('井上杏美天空之城','sky'),('王菲 因为爱情','song-yinweiaiqing'),
                         ('陈奕迅 因为爱情','song-yinweiaiqing')]:
        p.fill('#query',query)
        wait("id=>document.querySelector('.song')?.dataset.song===id",arg=target)
        if target=='sky':
            text=p.locator('.song').first.inner_text()
            assert '久石让' in text and '电影片头' in text and '井上杏美' not in text
    p.fill('#query','')
    for term,artist,sid in [
        ('久石譲','久石让','sky'),('Charlie Puth','Charlie Puth','song-see-you-again'),
        ('酷玩乐队','Coldplay','song-something-just-like-this'),
        ('共和时代','OneRepublic','song-apologize'),('Joe Hisaishi','久石让','sky'),
        ('王菲','王菲','song-yinweiaiqing'),('陈奕迅','陈奕迅','song-yinweiaiqing')]:
        click('#singers')
        p.fill('#who',term)
        assert p.locator('#whoList b').first.inner_text()==artist
        if sid=='sky' and artist=='久石让':p.screenshot(path=OUT/'performer-lookup.png')
        click('#whoList button:first-child')
        wait("!panel.open")
        assert p.locator(f'.song[data-song="{sid}"]').count()==1,(term,p.inner_text('#songs'))
        click(f'.song[data-song="{sid}"]')
        assert js('Wind.app.song.id')==sid
    info=js("""()=>({artists:Wind.artists.length,
        unique:new Set(Wind.artists.map(a=>a.id)).size,
        songs:Wind.library.length,
        duplicate:Wind.artists.filter(a=>a.ranks.size!==a.list.length).length,
        missing:Wind.artists.filter(a=>a.list.some((s,i)=>a.ranks.get(s.id)!==i)).length})""")
    assert info['unique']==info['artists'] and info['songs']==verify_catalog(p) and info['duplicate']==info['missing']==0
    print(info,flush=True)
