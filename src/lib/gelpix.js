/* Zuivere rekenstappen van de gel-editor (S129), zonder pagina of canvas, zodat de gel-worker
   (src/workers/gel.worker.js) en de editor zelf (src/engines/gelfoto.js) precies dezelfde code draaien.
   Letterlijk uit gelfoto.js gehaald; alleen leest procPixels de instellingen uit o in plaats van uit gf. */

/* glijdend gemiddelde met venster ±k */
export function smoothPx(a,k){ const h=Math.max(1,Math.round(k)), n=a.length, pre=new Float64Array(n+1); for(let i=0;i<n;i++) pre[i+1]=pre[i]+a[i]; const o=new Float32Array(n); for(let i=0;i<n;i++){ const lo=Math.max(0,i-h), hi=Math.min(n-1,i+h); o[i]=(pre[hi+1]-pre[lo])/(hi-lo+1); } return o; }
const smooth = smoothPx;

/* de pixelstap van gfProc(): d = RGBA (wordt overschreven met wat de editor toont), n = aantal pixels;
   o = {inv, con, bri, chan, gray, lut (tabel van gfLutTab of null)}
   → {sig, darkBands, clip (aantal), chanAuto (alleen bij kanaal 'auto')} */
export function procPixels(d, n, o) {
  const gray = new Float32Array(n);
  let chanAuto = null;
  const adj=v=>{ v=v/255; if(o.inv) v=1-v; v=(v-0.5)*o.con+0.5+o.bri/100; return v<0?0:v>1?1:v; };
  /* kanaal (S78): luminantie, één kleurkanaal, of automatisch het kanaal met de grootste spreiding */
  let ch=o.chan||'lum'; if(ch==='auto'){ let bs=-1; ['r','g','b'].forEach((q,o)=>{ let s1=0,s2=0,m=0; for(let p=0;p<n;p+=29){ const v=d[p*4+o]; s1+=v; s2+=v*v; m++; } const sd=s2/m-(s1/m)**2; if(sd>bs){ bs=sd; ch=q; } }); chanAuto=ch; }
  const ci={r:0,g:1,b:2}[ch], lut=o.lut||null;
  let clip=0; for(let i=0,p=0;p<n;i+=4,p++){ const l=ci==null?0.299*d[i]+0.587*d[i+1]+0.114*d[i+2]:d[i+ci]; const g=adj(l); gray[p]=g; if((g===0||g===1)&&l>0.5&&l<254.5) clip++; if(lut){ const q=Math.round(g*255)*3; d[i]=lut[q]; d[i+1]=lut[q+1]; d[i+2]=lut[q+2]; } else if(o.gray){ d[i]=d[i+1]=d[i+2]=g*255; } else { d[i]=adj(d[i])*255; d[i+1]=adj(d[i+1])*255; d[i+2]=adj(d[i+2])*255; } }

  const samp=[]; for(let p=0;p<n;p+=29) samp.push(gray[p]); samp.sort((a,b)=>a-b); const med=samp[samp.length>>1];
  const sig=new Float32Array(n); const darkBands=med>0.5; for(let p=0;p<n;p++) sig[p]=darkBands?1-gray[p]:gray[p];
  return {sig, darkBands, clip, chanAuto};
}

/* kamtanden (putjes) als referentie: zoekt in de bovenste helft een strook met regelmatig herhaalde horizontale randen;
   P = {w, h, sig} */
export function wellsCalc(P){ const {w}=P, g0=P.sig; if(w<40||P.h<40) return null;
  /* alleen de bovenste helft wordt gelezen (tot rij yMax+1); vervagen met straal 2 tot yMax+3 geeft daar dezelfde
     waarden als de hele foto vervagen (S129) */
  const h=Math.min(P.h,Math.round(P.h*0.5)+4), H=P.h;
  /* licht vervagen tegen ruis, dan verticale gradiënt (bovenkant/onderkant van de putjes) */
  const bl=(src,r)=>{ const t=new Float32Array(w*h), o=new Float32Array(w*h); for(let y=0;y<h;y++){ const row=src.subarray(y*w,(y+1)*w), sm=smooth(row,r); t.set(sm,y*w); } const col=new Float32Array(h); for(let x=0;x<w;x++){ for(let y=0;y<h;y++) col[y]=t[y*w+x]; const sm=smooth(col,r); for(let y=0;y<h;y++) o[y*w+x]=sm[y]; } return o; };
  const g=bl(g0,2), yMax=Math.round(H*0.5), x0=Math.round(w*0.03), x1=Math.round(w*0.97);
  const Ey=(x,y)=>Math.abs(g[(y+1)*w+x]-g[(y-1)*w+x]);
  const R=new Float32Array(yMax); for(let y=1;y<yMax;y++){ let s=0; for(let x=x0;x<x1;x++) s+=Ey(x,y); R[y]=s/(x1-x0); }
  const Rs=smooth(R,H/150), med=[...Rs].sort((a,b)=>a-b)[yMax>>1], hb=Math.max(2,Math.round(H/60)); let best=null;
  for(let yb=Math.max(hb+1,Math.round(H*0.04));yb<yMax-hb-1;yb++){ if(!(Rs[yb]>=Rs[yb-1]&&Rs[yb]>Rs[yb+1]&&Rs[yb]>1.5*med)) continue;
    const C0=new Float32Array(w); for(let y=yb-hb;y<=yb+hb;y++) for(let x=1;x<w-1;x++) C0[x]+=Ey(x,y); const C=smooth(C0,w/200), srt=[...C].sort((a,b)=>a-b), lo=srt[Math.floor(w*0.1)], hi=srt[Math.floor(w*0.9)], t=lo+0.35*(hi-lo);
    const runs=[]; let st=-1; for(let x=0;x<=w;x++){ const on=x<w&&C[x]>t; if(on&&st<0) st=x; if(!on&&st>=0){ const r=runs[runs.length-1]; if(r&&st-r[1]<w/80) r[1]=x-1; else runs.push([st,x-1]); st=-1; } }
    const xs=runs.filter(r=>r[1]-r[0]>w/60).map(r=>(r[0]+r[1])/2); if(xs.length<3) continue;
    const d=[]; for(let i=1;i<xs.length;i++) d.push(xs[i]-xs[i-1]); const ds=[...d].sort((a,b)=>a-b), pm=ds[ds.length>>1], ok=d.filter(v=>Math.abs(v-pm)<0.25*pm).length/d.length;
    const xk=xs.filter((x,i)=>(i>0&&Math.abs(x-xs[i-1]-pm)<0.25*pm)||(i<xs.length-1&&Math.abs(xs[i+1]-x-pm)<0.25*pm)); const sc=ok*xk.length; if(ok>=0.6&&xk.length>=3&&(!best||sc>best.sc)) best={sc,y:yb,xs:xk,pitch:pm}; }
  return best; }

/* De voorbereiding van een grote foto in de gel-worker (S129): de uitsnede (cr, in pixels van bm) op W × H tekenen,
   de pixelstap en de kamtanden. Werkt ook op de hoofddraad (OffscreenCanvas), voor de terugval van inWorker().
   → wat gfProc() en gfWells() zelf zouden maken, plus de RGBA om te tonen; de grote buffers verhuizen. */
export function gelPrep(bm, cr, W, H, o) {
  const c = new OffscreenCanvas(W, H), x = c.getContext('2d');
  x.drawImage(bm, cr.x, cr.y, cr.w, cr.h, 0, 0, W, H);
  if (bm.close) bm.close();
  const id = x.getImageData(0, 0, W, H), d = id.data, px = procPixels(d, W * H, o);
  return {rgba: d, sig: px.sig, darkBands: px.darkBands, clip: px.clip, chanAuto: px.chanAuto,
    wells: wellsCalc({w: W, h: H, sig: px.sig}), __transfer: [d.buffer, px.sig.buffer]};
}
