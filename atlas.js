"use strict";
const data=window.ATLAS, $=q=>document.querySelector(q);
const byId=new Map(data.nodes.map(n=>[n.id,n]));
const topicById=new Map(data.topics.map(t=>[t.id,t]));
const colors=["#66adff","#a28af3","#59c5d3","#e99e85","#eab35c","#929dec","#53c8a6","#b4d38b","#d184ae","#f27d7e","#cf9cd8","#99b292"];
const palette=Object.fromEntries(Object.keys(data.types).map((k,i)=>[k,colors[i]]));
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const clean=s=>s.toLocaleLowerCase().replace(/\s/g,"");
const linked=(kind,id,label,cl="chip")=>'<button class="'+cl+'" data-action="'+kind+'" data-id="'+esc(id)+'">'+esc(label)+'</button>';
const loc=x=>"PDF 第 "+x.page+" 页 · B"+x.block;
const fmt=n=>n.toLocaleString("zh-CN");
const srcTitle=s=>data.sources[s].title.replace(/^\d+(?=第|主编|总论|个人|目录)/,"");
const owner=n=>linked("card",n.id,n.title);
const detail=$("#detail"), article=$("article");let history=[],chosen="",type="",query="",showTopics=true,mode="graph";
const canvas=$("canvas"),ctx=canvas.getContext("2d");let scale=1,dx=0,dy=0,W=1,H=1,hover=null,drag=null;
const models=new Map(),refs=Object.entries(data.sources);
let visible=[],lines=[],selection=new Set(),graphLinks=[];
const dots=Object.entries(data.types).filter(([k])=>data.nodes.some(n=>n.type===k));
$("#overview").textContent=fmt(data.nodes.length)+" 个知识元　/　"+fmt(data.edges.length)+" 条正式关系　/　"+dots.length+" 种类型";
$("#source-count").textContent=refs.length+" 份 PDF · "+fmt(refs.reduce((n,[,s])=>n+s.pages,0))+" 页";
function setView(v){
 mode=v;["graph","sources","topics"].forEach(t=>$("#"+t).hidden=t!==v);
 document.querySelectorAll("nav button").forEach(b=>b.classList.toggle("on",b.dataset.view===v));
 if(v==="graph")resize();
}
document.querySelectorAll("nav button").forEach(b=>b.onclick=()=>setView(b.dataset.view));
function lists(){
 const rows=[["","全部",data.nodes.length],...dots.map(([k,z])=>[k,z,data.nodes.filter(n=>n.type===k).length])];
 $("#types").innerHTML=rows.map(([k,z,c])=>'<button data-kind="'+k+'" aria-pressed="'+(type===k)+'" class="'+(type===k?"chosen":"")+'"><span class="dot" style="--color:'+(palette[k]||"#9db8be")+'"></span>'+z+'<span>'+c+'</span></button>').join("");
}
function prep(){
 let seed=45917;function rng(){seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/4294967296}
 const nodes=[...data.topics.map(t=>({id:t.id,title:t.title,isTopic:true})),...data.nodes.map(n=>({id:n.id,title:n.title,type:n.type}))];
 for(const n of nodes){n.x=(rng()-.5)*700;n.y=(rng()-.5)*520;n.vx=n.vy=0;models.set(n.id,n)}
 graphLinks=[...data.edges.map(e=>({a:e.a,b:e.b,topic:false})),...data.topics.flatMap(t=>t.members.map(m=>({a:t.id,b:m.id,topic:true})))];
 for(let pass=0;pass<260;pass++){
  for(const n of nodes){n.vx-=n.x*.005;n.vy-=n.y*.006}
  for(let i=0;i<nodes.length;i++)for(let j=0;j<i;j++){
   const a=nodes[i],b=nodes[j],x=a.x-b.x,y=a.y-b.y,s=x*x+y*y+.5,f=1450/(s*Math.sqrt(s));
   a.vx+=x*f;a.vy+=y*f;b.vx-=x*f;b.vy-=y*f;
  }
  for(const e of graphLinks){
   const a=models.get(e.a),b=models.get(e.b),x=a.x-b.x,y=a.y-b.y,d=Math.hypot(x,y)||1,f=(d-(e.topic?58:30))/d*(e.topic?.024:.065);
   a.vx-=x*f;a.vy-=y*f;b.vx+=x*f;b.vy+=y*f;
  }
  for(const n of nodes){n.vx*=.68;n.vy*=.68;n.x+=n.vx;n.y+=n.vy}
 }
 for(const n of nodes)n.x*=1.26;
}
function cardURL(n){
 const path="03-knowledge/"+encodeURI(n.path.replaceAll("\\","/"));
 return document.documentElement.dataset.single==="yes"&&!decodeURI(location.pathname).includes("/03-knowledge/")?"https://github.com/ym2573893-web/zhishiku-zuoye/blob/main/"+path:path
}
function matches(n){
 if(type&&n.type!==type)return false;
 return !query||clean([n.title,n.en,data.types[n.type],...n.topics.map(t=>topicById.get(t).title),...n.claims.map(c=>c.zh)].join(" ")).includes(clean(query))
}
function filter(recenter=false){
 lists();const found=data.nodes.filter(matches);selection=new Set(found.map(n=>n.id));
 const ts=showTopics?data.topics.filter(t=>t.members.some(m=>selection.has(m.id))):[];
 visible=[...found,...ts].map(o=>models.get(o.id));const ids=new Set(visible.map(n=>n.id));
 lines=graphLinks.filter(e=>ids.has(e.a)&&ids.has(e.b));
 $("#counts").textContent=found.length+" 知识元 · "+lines.filter(e=>!e.topic).length+" 正式关系";
 $("#matches").innerHTML=query?(found.slice(0,12).map(n=>linked("card",n.id,n.title,"hit")).join("")||'<small>没有匹配条目</small>'):"";
 if(recenter)fit();else paint();
}
function fit(){
 if(!visible.length){scale=1;dx=dy=0;paint();return}
 const xx=visible.map(n=>n.x),yy=visible.map(n=>n.y),x0=Math.min(...xx),x1=Math.max(...xx),y0=Math.min(...yy),y1=Math.max(...yy);
 scale=Math.min((W-85)/Math.max(80,x1-x0),(H-115)/Math.max(80,y1-y0),3.5);
 scale=Math.max(.12,scale);dx=-(x0+x1)*scale/2;dy=-(y0+y1)*scale/2;paint()
}
function resize(){
 if(mode!=="graph")return;
 const box=canvas.getBoundingClientRect();if(!box.width)return;
 W=box.width;H=box.height;const ratio=Math.min(2,window.devicePixelRatio||1);
 canvas.width=Math.round(W*ratio);canvas.height=Math.round(H*ratio);ctx.setTransform(ratio,0,0,ratio,0,0);fit()
}
function pos(n){return [W/2+dx+n.x*scale,H/2+dy+n.y*scale]}
function paint(){
 ctx.clearRect(0,0,W,H);const focus=hover||models.get(chosen),adj=new Set();
 for(const e of lines){
  const a=models.get(e.a),b=models.get(e.b),active=focus&&(focus===a||focus===b);
  if(active){adj.add(a.id);adj.add(b.id)}
  const [x,y]=pos(a),[u,v]=pos(b);
  ctx.strokeStyle=active?"#b7e4d5":e.topic?"#557d8f78":"#93b8cfb0";ctx.lineWidth=active?1.8:e.topic?.75:1.25;
  ctx.setLineDash(e.topic?[2,3]:[]);ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(u,v);ctx.stroke()
 }
 ctx.setLineDash([]);const used=[];
 for(const n of [...visible].sort((a,b)=>Number(!!b.isTopic)-Number(!!a.isTopic))){
  const [x,y]=pos(n),active=focus===n||adj.has(n.id),r=n.isTopic?6:active?5.8:4.2;
  ctx.fillStyle=n.isTopic?"#85b6aa":palette[n.type];ctx.beginPath();
  if(n.isTopic){ctx.moveTo(x,y-r);ctx.lineTo(x+r,y);ctx.lineTo(x,y+r);ctx.lineTo(x-r,y);ctx.closePath()}else ctx.arc(x,y,r,0,Math.PI*2);
  ctx.fill();if(active){ctx.strokeStyle="#e2fff5";ctx.lineWidth=1;ctx.stroke()}
  if(active||visible.length<25||n.isTopic||scale>2.2){
   const label=n.title;ctx.font=(n.isTopic?"600 ":"")+"11px sans-serif";const width=ctx.measureText(label).width,xx=x+8,yy=y+4;
   if(!active&&used.some(b=>xx<b[2]&&xx+width>b[0]&&yy-11<b[3]&&yy>b[1]))continue;
   if(xx+width>W-4||yy<43||yy>H-28)continue;
   ctx.strokeStyle="#0a1b2b";ctx.lineWidth=3;ctx.strokeText(label,xx,yy);ctx.fillStyle=active?"#effff9":n.isTopic?"#b8d9d1":"#a6bcce";ctx.fillText(label,xx,yy);used.push([xx,yy-11,xx+width,yy+1])
  }
 }
 if(!visible.length){ctx.fillStyle="#b3c8d6";ctx.textAlign="center";ctx.fillText("没有匹配的知识元",W/2,H/2);ctx.textAlign="left"}
}
function zoom(r,x=W/2,y=H/2){
 const next=Math.max(.1,Math.min(20,scale*r)),k=next/scale;
 dx=x-W/2-(x-W/2-dx)*k;dy=y-H/2-(y-H/2-dy)*k;scale=next;paint()
}
function nearest(x,y){
 let target=null,best=12;
 for(const n of visible){const [a,b]=pos(n),d=Math.hypot(x-a,y-b);if(d<best){target=n;best=d}}return target
}
canvas.onwheel=e=>{e.preventDefault();zoom(e.deltaY>0?.88:1.14,e.offsetX,e.offsetY)};
canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);drag={x:e.clientX,y:e.clientY,a:dx,b:dy,moved:false}};
canvas.onpointermove=e=>{
 if(drag){const x=e.clientX-drag.x,y=e.clientY-drag.y;if(Math.hypot(x,y)>3)drag.moved=true;dx=drag.a+x;dy=drag.b+y;hover=null}
 else hover=nearest(e.offsetX,e.offsetY);
 const tip=$("#tooltip");tip.hidden=!hover;if(hover){tip.textContent=hover.title;tip.style.left=Math.min(e.offsetX+14,W-140)+"px";tip.style.top=Math.max(4,e.offsetY-25)+"px"}paint()
};
canvas.onpointerup=e=>{if(drag&&!drag.moved){const n=nearest(e.offsetX,e.offsetY);if(n)openItem(n.isTopic?"topic":"card",n.id)}drag=null};
canvas.onpointercancel=()=>drag=null;canvas.onpointerleave=()=>{hover=null;$("#tooltip").hidden=true;paint()};
$("#in").onclick=()=>zoom(1.3);$("#out").onclick=()=>zoom(1/1.3);$("#fit").onclick=fit;
$("#clear").onclick=()=>{query=type=chosen="";$("#search").value="";$("#topic-switch").checked=showTopics=true;filter(true)};
$("#topic-switch").onchange=e=>{showTopics=e.target.checked;filter(true)};
$("#types").onclick=e=>{const b=e.target.closest("button");if(b){type=b.dataset.kind;filter(true)}};
$("#search").oninput=e=>{query=e.target.value.trim();filter(true)};
function sourceList(){
 const q=clean($("#source-search").value),full=$("#local-search").checked&&window.PAGES;
 const rows=refs.map(([id,s])=>{
  const hits=q&&full?window.PAGES[id].filter(b=>clean(b.t).includes(q)):[];
  if(q&&!clean(srcTitle(id)+" "+s.sections.map(x=>x.title).join(" ")).includes(q)&&!hits.length)return "";
  const note=hits.length?"全文匹配 "+hits.length+" 个段块":"已核对 "+s.pages+" 页 · "+s.sections.length+" 个解析标题";
  return '<button class="tile" data-action="source" data-id="'+esc(id)+'"><small>卷 '+s.volume+'　/　'+s.pages+' 页</small><strong>'+esc(srcTitle(id))+'</strong><span>'+note+'</span></button>'
 }).join("");$("#source-list").innerHTML=rows||'<p class="empty">没有匹配的来源</p>'
}
$("#source-search").oninput=sourceList;$("#local-search").onchange=sourceList;
function topicList(){ $("#hierarchy-list").innerHTML=data.structure.map(n=>"<p><strong>"+esc(n.title)+"</strong> · "+esc(n.question)+"<br><small>"+esc(n.members.map(k=>topicById.get(k)?.title||data.structure.find(t=>t.id===k).title).join("、"))+"</small></p>").join(""); $("#topic-list").innerHTML=data.topics.map(t=>'<button class="tile" data-action="topic" data-id="'+t.id+'"><small>'+t.members.length+' 个知识元</small><strong>'+esc(t.title)+'</strong><span>'+esc(t.question)+'</span></button>').join("") }
function openItem(kind,id,save=true){
 const render=(s)=>{article.innerHTML=s;detail.scrollTop=0};
 if(save)history.push([kind,id]);$("#back").hidden=history.length<2;
 if(kind==="card"){
  const n=byId.get(id);chosen=id;paint();
  const edges=data.edges.filter(e=>e.a===id||e.b===id);
  render('<div class="meta">'+data.types[n.type]+'　/　原书支持</div><h2>'+esc(n.title)+'</h2><p class="en">'+esc(n.en)+'</p><h3>知识陈述与证据</h3>'+n.claims.map(c=>'<p>'+esc(c.zh)+'</p><p class="en">'+esc(c.en)+'</p><blockquote>'+esc(c.quote)+'</blockquote>'+linked("source",c.source,srcTitle(c.source))+linked("page",c.source+"@"+c.page,loc(c))).join("")+
   (edges.length?'<h3>正式关系</h3>'+edges.map(e=>'<p>'+owner(byId.get(e.a))+' → '+esc(e.label)+' → '+owner(byId.get(e.b))+'</p><small>'+esc(srcTitle(e.source))+' · '+loc(e)+'</small><blockquote>'+esc(e.quote)+'</blockquote>').join(""):"")+
   (n.topics.length?'<h3>研究主题</h3>'+n.topics.map(t=>linked("topic",t,topicById.get(t).title)).join(""):"")+'<p><a href="'+cardURL(n)+'">Markdown 知识卡 ↗</a></p>')
 }else if(kind==="topic"){
  const t=topicById.get(id);
  render('<div class="meta">研究主题 · '+t.members.length+' 个知识元</div><h2>'+esc(t.title)+'</h2><p>'+esc(t.question)+'</p><h3>研究边界</h3><p>'+esc(t.boundary)+'</p>'+
  [...new Set(t.members.map(m=>m.role))].map(r=>'<h3>'+esc(r)+'</h3>'+t.members.filter(m=>m.role===r).map(m=>owner(byId.get(m.id))).join("")).join(""))
 }else if(kind==="source"){
  const s=data.sources[id],cards=data.nodes.filter(n=>n.claims.some(c=>c.source===id)),local=window.PAGES?.[id],q=clean($("#source-search").value);
  let hits=local&&q&&$("#local-search").checked?local.filter(b=>clean(b.t).includes(q)):[];
  render('<div class="meta">《世界设计史》卷 '+s.volume+' · '+s.pages+' 页</div><h2>'+esc(srcTitle(id))+'</h2><p>'+esc(s.pdf)+'</p><small>'+esc(s.match)+' · '+s.blocks+' 个有文本的段块</small>'+
  '<h3>来源内的知识卡</h3>'+(cards.map(owner).join("")||'<p>本文件用于目录定位。</p>')+
  '<h3>解析标题与页码</h3>'+s.sections.map(h=>linked("page",id+"@"+h.p,"p."+h.p+"　"+h.title)).join("")+
  (hits.length?'<h3>全文命中</h3>'+hits.slice(0,60).map(h=>linked("page",id+"@"+h.p,"p."+h.p+" · B"+h.b+" "+h.t.slice(0,40))).join(""):"")+
  (local?'<h3>本机转写</h3>'+linked("page",id+"@1","从第一页阅读")+" <a href='../"+esc(encodeURI(s.pdf))+"'>打开原始 PDF ↗</a>":""))
 }else if(kind==="page"){
  const [sid,raw]=id.split("@"),p=+raw,s=data.sources[sid],blocks=window.PAGES?.[sid]?.filter(b=>b.p===p);
  render('<div class="meta">'+esc(srcTitle(sid))+' · PDF 第 '+p+' 页</div><h2>页内记录</h2>'+
  (blocks?blocks.map(b=>'<small>B'+b.b+'</small><p>'+esc(b.t)+'</p>').join("")||'<p>本页没有文字段块。</p>':data.nodes.flatMap(n=>n.claims.filter(c=>c.source===sid&&c.page===p).map(c=>owner(n)+'<blockquote>'+esc(c.quote)+'</blockquote>')).join("")||'<p>本页已登记。完整转写可在本机版阅读。</p>')+
  (blocks?"<p><a href='../"+esc(encodeURI(s.pdf))+"#page="+p+"'>查看本机 PDF 第 "+p+" 页 ↗</a></p>":"")+(p>1?linked("page",sid+"@"+(p-1),"上一页"):"")+(p<s.pages?linked("page",sid+"@"+(p+1),"下一页"):""))
 }else if(kind==="list"){render('<div class="meta">当前筛选</div><h2>知识元列表</h2>'+data.nodes.filter(matches).map(owner).join(""))}
 if(!detail.open)detail.showModal()
}
document.onclick=e=>{const b=e.target.closest("[data-action]");if(b)openItem(b.dataset.action,b.dataset.id)};
$("#close").onclick=()=>detail.close();detail.onclose=()=>{history=[]};
$("#back").onclick=()=>{if(history.length>1){history.pop();openItem(...history.at(-1),false)}};
$("#list-open").onclick=()=>openItem("list","");
prep();lists();sourceList();topicList();filter(true);new ResizeObserver(resize).observe(canvas);
if(location.protocol==="file:"||["localhost","127.0.0.1"].includes(location.hostname)){
 const script=document.createElement("script");script.src="local-sources/fulltext.js";script.onload=()=>{$("#local-label").hidden=false;sourceList()};document.head.append(script)
}