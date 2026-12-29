"""Browser UI tests for cancellable WAV export, late-callback isolation & real short-song export."""
from browser_lab import lab, OUT
import io
import wave


def main():
    with lab(1366, 850) as p:
        js, wait, click = p.evaluate, p.wait_for_function, p.click
        p.set_default_timeout(15000)

        downloads = []
        p.on("download", lambda d: downloads.append(d.suggested_filename))

        # Select a short song and install controllable deferred stub for W.bounce.render
        js("() => Wind.app.selectSong('star')")
        assert js("Wind.app.song.id==='star'")
        js(
            """() => {
              window.__origRender = Wind.bounce.render;
              window.__jobs = [];
              Wind.bounce.render = (_plan, _part, params = {}) => {
                let resolve, reject;
                const promise = new Promise((res, rej) => { resolve = res; reject = rej; });
                const rec = {
                  signal: params.signal,
                  onProgress: params.onProgress,
                  resolve,
                  reject,
                  makeDummyBuf: () => new AudioBuffer({ length: 2400, numberOfChannels: 2, sampleRate: 24000 }),
                };
                window.__jobs.push(rec);
                return promise;
              };
            }"""
        )

        # 1. Start WAV export -> progress updates, 320px fits cleanly, #cancelAudio cancels immediately
        click("#output")
        wait("panel.open && !!document.getElementById('saveAudio')")
        click("#saveAudio")
        wait("window.__jobs.length === 1 && !!document.getElementById('cancelAudio')")
        assert p.is_disabled("#saveAudio") and p.is_disabled("#saveBacking")

        js("() => window.__jobs[0].onProgress(0.25)")
        wait("audioExportStatus.textContent.includes('25%')")

        p.set_viewport_size({"width": 320, "height": 740})
        p.wait_for_timeout(160)
        overflow = js(
            "() => ['#panel', '#panelBody', '#audioExportStatus'].filter(s => {"
            "  const el = document.querySelector(s);"
            "  return !el || !el.clientWidth || el.scrollWidth > el.clientWidth + 2;"
            "})"
        )
        assert not overflow, f"320px horizontal overflow: {overflow}"
        p.locator('#cancelAudio').scroll_into_view_if_needed()
        p.screenshot(path=OUT/'audio-export-phone.png')
        p.set_viewport_size({"width": 1366, "height": 850})

        click("#cancelAudio")
        wait("!document.getElementById('cancelAudio') && !saveAudio.disabled && !saveBacking.disabled")
        assert js("() => window.__jobs[0].signal.aborted === true")
        assert "已取消" in p.inner_text("#audioExportStatus")

        # Late progress & late resolve after cancel must NOT overwrite status or trigger download
        js(
            """() => {
              const j = window.__jobs[0];
              j.onProgress(0.88);
              j.resolve(j.makeDummyBuf());
            }"""
        )
        p.wait_for_timeout(80)
        assert not downloads, f"Cancelled export triggered download: {downloads}"
        assert "已取消" in p.inner_text("#audioExportStatus") and "88%" not in p.inner_text("#audioExportStatus")

        # 2. Retry export -> close panel mid-render -> switch song -> reopen -> late callbacks ignored
        click("#saveBacking")
        wait("window.__jobs.length === 2 && !!document.getElementById('cancelAudio')")
        p.keyboard.press("Escape")
        wait("!panel.open")
        wait("window.__jobs[1].signal.aborted === true")

        js("() => Wind.app.selectSong('tiger')")
        assert js("Wind.app.song.id==='tiger'")
        click("#output")
        wait("panel.open && !!document.getElementById('saveAudio')")
        assert not p.is_disabled("#saveAudio") and not p.is_disabled("#saveBacking")

        js(
            """() => {
              const j = window.__jobs[1];
              j.onProgress(0.95);
              j.resolve(j.makeDummyBuf());
            }"""
        )
        p.wait_for_timeout(80)
        assert not downloads, f"Closed-panel export triggered download: {downloads}"
        assert "95%" not in p.inner_text("#audioExportStatus")
        assert not p.is_disabled("#saveAudio") and not p.is_disabled("#saveBacking")

        # 3. A close event can fire after a new dialog has already opened.
        # The previous dialog must never touch a new job's buttons or signal.
        click('#saveAudio')
        wait('window.__jobs.length===3')
        js("""() => {
            panel.close();
            document.getElementById('output').click();
            document.getElementById('saveBacking').click();
        }""")
        wait("window.__jobs.length===4 && window.__jobs[2].signal.aborted")
        js("""() => {
            const old=__jobs[2],now=__jobs[3];
            now.onProgress(.45);old.onProgress(.9);old.resolve(old.makeDummyBuf());
        }""")
        wait("audioExportStatus.innerText.includes('45%')")
        assert js("!__jobs[3].signal.aborted && saveAudio.disabled && saveBacking.disabled")
        js("() => __jobs[3].reject(new Error('测试导出失败'))")
        wait("!saveAudio.disabled && !saveBacking.disabled && audioExportStatus.textContent==='测试导出失败'")
        assert not downloads

        # 4. Restore real W.bounce.render and perform actual WAV export on a short song.
        js("() => { Wind.bounce.render = window.__origRender; }")
        with p.expect_download(timeout=30000) as dl:
            click("#saveAudio")
        wav_bytes = dl.value.path().read_bytes()
        assert wav_bytes.startswith(b"RIFF") and len(wav_bytes) > 1000
        assert dl.value.suggested_filename.startswith('两只老虎') and len(downloads)==1
        wait("!document.getElementById('cancelAudio') && !saveAudio.disabled && !saveBacking.disabled")
        assert "音频已生成" in p.inner_text("#audioExportStatus")

        p.keyboard.press("Escape")
        wait("!panel.open")

        # 5. Real offline graph. Pre-cancellation, cancellation at the first
        # render boundary, and complete export using only the new schedule.
        result=js("""async () => {
          const w=Wind;
          w.app.selectSong('pop-516',false);
          const p=w.app.player,records=[];
          for(const mode of ['before','mid','complete']){
            const ctl=new AbortController(),steps=[];
            let voices=0,error=null,seconds=0;
            const inst=w.instruments,play=inst.accompaniment;
            inst.accompaniment=(...args)=>{voices++;return play(...args)};
            try{
              if(mode==='before')ctl.abort();
              const b=await w.bounce.render(p.plan,p.part,{...p.opts,signal:ctl.signal,onProgress:f=>{
                steps.push(f);
                if(mode==='mid' && f>0 && f<1)ctl.abort();
              }},mode==='complete'?16.25:Infinity);
              seconds=b.duration;
            }catch(e){error=e.name}
            finally{inst.accompaniment=play}
            records.push({mode,steps,error,voices,seconds});
          }
          return records;
        }""")
        before,mid,done=result
        assert before['error']=='AbortError' and not before['voices'] and not before['steps'],before
        assert mid['error']=='AbortError' and 0<mid['voices']<done['voices'] and mid['steps'][-1]<1,mid
        assert done['error'] is None and done['seconds']==16.25,done
        assert sorted(set(done['steps']))==done['steps'] and done['steps'][0]==0 and done['steps'][-1]==1,done
        print('Real audio cancellation',result,flush=True)

        # 6. Exercise the actual button, real background graph, and a new
        # download. Do not control the speed or resolution of any callbacks.
        js("""()=>{
            window.__realEvents=[];
            Wind.bounce.render=async (...args)=>{
              const name=Wind.app.song.name;
              try{
                const buf=await __origRender(...args);
                __realEvents.push([name,'ok']);return buf;
              }catch(e){__realEvents.push([name,e.name]);throw e}
            }
        }""")
        assert js("Wind.app.song.name==='晴天'")
        click('#output')
        click('#saveAudio')
        wait("cancelAudio.isConnected && /[1-9]\\d*%/.test(audioExportStatus.textContent)")
        click('#cancelAudio')
        assert '已取消' in p.inner_text('#audioExportStatus')
        p.keyboard.press('Escape')
        wait('!panel.open')
        js("()=>Wind.app.selectSong('tiger',false)")
        expected=js("()=>{const p=Wind.app.player.plan;return p.clock.total-p.clock.at(-p.intro.beats)+.8}")
        click('#output')
        with p.expect_download(timeout=30000) as dl:
            click('#saveBacking')
        wait("__realEvents.length===2")
        assert sorted(js('__realEvents'))==sorted([['晴天','AbortError'],['两只老虎','ok']])
        with wave.open(io.BytesIO(dl.value.path().read_bytes())) as wav:
            assert abs(wav.getnframes()/wav.getframerate()-expected)<1/24000
        assert downloads==['两只老虎-示范.wav','两只老虎-伴奏.wav'],downloads
        print('Real clicks, no stale download',downloads,flush=True)
        print("export_cancel OK", flush=True)


if __name__ == "__main__":
    main()
