// Follow one complete staff/tab system. The practice score scrolls the page,
// while the source recording preview owns a separate scrollable viewport.
(() => {
  'use strict';
  const reduced=matchMedia('(prefers-reduced-motion: reduce)');
  window.Wind.rowFollow=function(host,pageBounds){
    const viewport=pageBounds?window:host;
    let active=null,frame=0;
    function stop(reset=false){
      cancelAnimationFrame(frame);frame=0;
      active?.classList.remove('playing-row');active=null;
      // Keep the margins when a reader takes over, so the page stays put.
      if(reset){
        host.style.removeProperty('--before-row');
        host.style.removeProperty('--after-row');
      }
    }
    function center(cell,{animate=true,highlight=true,onlyHidden=false}={}){
      const row=cell?.ownerSVGElement;
      if(!row||row===active)return;
      stop();
      const start=pageBounds?window.scrollY:host.scrollTop;
      const {top,bottom}=pageBounds?pageBounds():{top:0,bottom:host.clientHeight};
      const height=bottom-top;
      if(height<=0)return;
      const base=host.getBoundingClientRect().top;
      const origin=pageBounds?0:base+host.clientTop;
      const rect=row.getBoundingClientRect();
      if(onlyHidden&&rect.top-origin>=top-1&&rect.bottom-origin<=bottom-7)return;
      const middle=(top+bottom)/2;
      // First and last rows need enough scroll range to reach the same line.
      // The page header and player already supply some of that space.
      const before=middle-host.firstElementChild.getBoundingClientRect().height/2-(pageBounds?base+start:0);
      const after=height/2-host.lastElementChild.getBoundingClientRect().height/2;
      host.style.setProperty('--before-row',Math.max(0,before)+'px');
      host.style.setProperty('--after-row',Math.max(0,after)+'px');
      if(highlight){
        active=row;
        row.classList.add('playing-row');
      }
      // On very short screens preserve the holes and slide marks at the foot.
      const goal=rect.height>height?bottom-8-rect.height:middle-rect.height/2;
      const delta=row.getBoundingClientRect().top-origin-goal;
      const move=t=>viewport.scrollTo({top:start+delta*t,behavior:'instant'});
      if(!animate||reduced.matches||Math.abs(delta)<2||Math.abs(delta)>Math.max(height,rect.height*1.5)){
        move(1);return;
      }
      const begin=performance.now();
      function glide(now){
        const t=Math.min(1,Math.max(0,(now-begin)/250));
        move(t*t*(3-2*t));
        frame=t<1?requestAnimationFrame(glide):0;
      }
      frame=requestAnimationFrame(glide);
    }
    return {center,stop};
  };
})();
