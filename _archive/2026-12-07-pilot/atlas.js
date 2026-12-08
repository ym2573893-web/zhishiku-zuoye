"use strict";
(() => {
  const $ = q => document.querySelector(q);
  const data = window.ATLAS;
  const escape = value => String(value ?? "").replace(/[&<>"']/g, c => ({
    "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"
  }[c]));
  const format = n => n.toLocaleString("zh-CN");
  const normalize = text => String(text ?? "").toLocaleLowerCase().replace(/\s/g, "");
  const colors = {
    person:"#3b82f6",institution:"#8b5cf6",place:"#06b6c8",work:"#f59e0b",
    publication:"#6366f1",term:"#10b981",procedure:"#ec4899",event:"#ef4444",
    building:"#c9a47d",concept:"#a78bfa",culture:"#62c2ad",civilization:"#a5b889",
    family:"#c392ab",archive:"#a3b8cb","political-entity":"#d8876c"
  };
  const order = ["person","institution","place","work","publication","term","procedure","event"];
  const canvas = $("canvas");
  const context = canvas.getContext("2d");
  const detail = $("#detail");
  const article = $("article");
  let query = "", filterType = "", selected = null, hovered = null, drag = null;
  let width = 1, height = 1, transform = d3.zoomIdentity, visible = [], visibleEdges = [];
  let history = [], focusBeforeDetail = null, searchTimer, paintCount = 0;
  const fail = message => {
    $("#load-error").hidden = false;
    $("#load-error").textContent = message;
  };
  if (!data || !Array.isArray(data.nodes) || !Array.isArray(data.edges)) {
    fail("知识库数据加载失败，请确认 graph-data.js 与页面位于同一目录。");
    return;
  }
  const nodes = data.nodes.map(n => ({ ...n }));
  const nodeById = new Map(nodes.map(n => [n.id, n]));
  if (nodeById.size !== nodes.length) {
    fail("知识元 ID 重复，请重新检查知识库索引。");
    return;
  }
  const relations = data.edges.map(e => ({ ...e, kind: e.kind || "explicit" }));
  const edgeById = new Map();
  const relationIndex = new Map(nodes.map(n => [n.id, []]));
  const visualEdges = [];
  for (const e of relations) {
    if (edgeById.has(e.id)) {
      fail("关系 ID 重复，请重新检查关系索引。");
      return;
    }
    edgeById.set(e.id, e);
    if (nodeById.has(e.a) && nodeById.has(e.b)) {
      if (e.kind === "inferred" && (!e.rule || !e.premises?.length)) {
        fail("规则推断缺少规则或前提记录，请补齐推断依据。");
        return;
      }
      visualEdges.push(e);
      relationIndex.get(e.a).push(e);
      relationIndex.get(e.b).push(e);
    }
  }
  const activeTypes = [...new Set(nodes.map(n => n.type))].sort((a,b) => {
    const ai = order.includes(a) ? order.indexOf(a) : order.length;
    const bi = order.includes(b) ? order.indexOf(b) : order.length;
    return ai-bi || a.localeCompare(b);
  });
  const typeLabel = type => type === "procedure" ? "程序" : data.types[type] || type;
  const sourceTitle = sid => data.sources[sid]?.title || sid;
  const span = c => "PDF 第 " + c.page + " 页 · B" + c.block;
  const action = (kind,id,label) => '<button data-action="' + kind + '" data-id="' + escape(id) + '">' + escape(label) + '</button>';
  const metrics = {
    nodes: nodes.length,
    visualEdges: visualEdges.length,
    explicit: visualEdges.filter(e => e.kind === "explicit").length,
    inferred: visualEdges.filter(e => e.kind === "inferred").length,
    indexedEdges: relations.length,
    types: activeTypes.length
  };
  $("#node-total").textContent = format(metrics.nodes);
  $("#edge-total").textContent = format(metrics.visualEdges);
  $("#type-total").textContent = format(metrics.types);
  const stats = new Map(activeTypes.map(t => [t,nodes.filter(n => n.type === t).length]));
  let adjacency = new Set(), adjacentNodes = new Set();
  function setSelection(id) {
    selected = nodeById.get(id) || null;
    adjacency = new Set(selected ? relationIndex.get(id).map(e => e.id) : []);
    adjacentNodes = new Set(selected ? relationIndex.get(id).flatMap(e => [e.a,e.b]) : []);
    $("#selection").hidden = !selected;
    if (selected) $("#selection span").textContent = selected.title + " · " + relationIndex.get(id).length + " 条邻接关系";
    queuePaint();
  }
  function renderTypes() {
    $("#types").innerHTML = [["", "全部", nodes.length], ...activeTypes.map(t => [t,typeLabel(t),stats.get(t)])]
      .map(([type,label,count]) => '<button class="' + (filterType === type ? "on" : "") +
        '" aria-pressed="' + (filterType === type) + '" data-type="' + escape(type) +
        '"><span class="dot" style="--dot:' + (colors[type] || "#819aaf") + '"></span><span>' +
        escape(label) + '</span><span class="count">' + format(count) + '</span></button>').join("");
  }
  function match(n) {
    if (filterType && n.type !== filterType) return false;
    if (!query) return true;
    const tags = [...(n.aliases || []), ...(n.tags || []), ...(n.topics || []).map(id => data.topics?.find(t => t.id === id)?.title || id)];
    return normalize([n.title,n.en,...tags].join(" ")).includes(normalize(query));
  }
  function filter() {
    visible = nodes.filter(match);
    const ids = new Set(visible.map(n => n.id));
    visibleEdges = visualEdges.filter(e => ids.has(e.a) && ids.has(e.b));
    $("#counts").textContent = (filterType ? typeLabel(filterType) : "全部类型") + "：" +
      format(visible.length) + " 个节点，" + format(visibleEdges.length) + " 条关系。";
    $("#empty").hidden = visible.length !== 0;
    $("#matches").hidden = !query;
    $("#matches").innerHTML = visible.length ? visible.slice(0,30).map(n =>
      '<button data-action="select" data-id="' + escape(n.id) + '">' + escape(n.title) +
      '<small>' + escape(n.en || typeLabel(n.type)) + '</small></button>').join("") : "<p>没有匹配的知识元</p>";
    if (selected && !ids.has(selected.id)) setSelection(null);
    renderTypes();
    queuePaint();
  }

  // Positions depend only on IDs and formal edges. Topic membership does not create visual links.
  nodes.forEach((n,i) => {
    if (!Number.isFinite(n.x) || !Number.isFinite(n.y)) {
      const angle = i * Math.PI * (3 - Math.sqrt(5));
      const r = Math.sqrt(i + .5) * 15;
      n.x = r * Math.cos(angle); n.y = r * Math.sin(angle);
    }
  });
  const layoutEdges = visualEdges.map(e => ({ source:e.a,target:e.b }));
  const simulation = d3.forceSimulation(nodes).stop().randomSource(d3.randomLcg(.418))
    .force("link",d3.forceLink(layoutEdges).id(n => n.id).distance(nodes.length > 1000 ? 15 : 38).strength(.25))
    .force("charge",d3.forceManyBody().strength(nodes.length > 1000 ? -8 : -40).theta(.9))
    .force("x",d3.forceX(0).strength(.012))
    .force("y",d3.forceY(0).strength(.016))
    .alphaDecay(.035);
  const count = nodes.every(n => n.layout_version) ? 0 : 170;
  for (let i=0; i<count; i++) simulation.tick();
  simulation.stop();
  nodes.forEach(n => { n.x *= 1.35; });
  const tree = d3.quadtree(nodes,n => n.x,n => n.y);
  const zoom = d3.zoom().scaleExtent([.04,80]).on("zoom",event => {
    transform = event.transform; queuePaint();
  }).filter(event => event.type !== "dblclick" && (!event.ctrlKey || event.type === "wheel") && !event.button);
  d3.select(canvas).call(zoom).on("dblclick.zoom", null);
  function fit() {
    if (!visible.length || width <= 0 || height <= 0) return;
    const xs = d3.extent(visible,n => n.x), ys = d3.extent(visible,n => n.y);
    const scale = Math.min((width-45)/Math.max(50,xs[1]-xs[0]),(height-40)/Math.max(50,ys[1]-ys[0]),4);
    const next = d3.zoomIdentity.translate(width/2,height/2).scale(scale).translate(-(xs[0]+xs[1])/2,-(ys[0]+ys[1])/2);
    d3.select(canvas).call(zoom.transform,next);
  }
  function resize() {
    const r = canvas.getBoundingClientRect();
    if (r.width === width && r.height === height) return;
    width = r.width; height = r.height;
    const ratio = Math.min(2,devicePixelRatio || 1);
    canvas.width = Math.round(width*ratio); canvas.height = Math.round(height*ratio);
    context.setTransform(ratio,0,0,ratio,0,0);
    fit();
  }
  function queuePaint() {
    paint();
  }
  function paint() {
    paintCount++;
    context.clearRect(0,0,width,height);
    context.fillStyle = "#081929";
    context.fillRect(0,0,width,height);
    const position = n => [transform.applyX(n.x),transform.applyY(n.y)];
    for (const [kind,stroke,dash] of [["explicit","rgba(124,158,181,.31)",[]],["inferred","rgba(112,143,167,.25)",[2,3]]]) {
      context.strokeStyle = stroke; context.lineWidth = .6; context.setLineDash(dash); context.beginPath();
      for (const e of visibleEdges) {
        if (e.kind !== kind || adjacency.has(e.id)) continue;
        const [x,y] = position(nodeById.get(e.a)),[u,v] = position(nodeById.get(e.b));
        context.moveTo(x,y); context.lineTo(u,v);
      }
      context.stroke();
    }
    context.setLineDash([]);
    if (selected) {
      context.strokeStyle = "#9dbaff"; context.lineWidth = 1.2; context.beginPath();
      for (const e of visibleEdges) {
        if (!adjacency.has(e.id)) continue;
        const [x,y] = position(nodeById.get(e.a)),[u,v] = position(nodeById.get(e.b));
        context.moveTo(x,y); context.lineTo(u,v);
      }
      context.stroke();
    }
    for (const n of visible) {
      const [x,y] = position(n);
      if (x < -20 || y < -20 || x > width+20 || y > height+20) continue;
      const active = selected?.id === n.id || adjacentNodes.has(n.id);
      const r = active || hovered?.id === n.id ? 3.2 : nodes.length > 1000 ? 1 : 2;
      context.fillStyle = active ? colors[n.type] || "#d3e3f4" : nodes.length > 1000 ? "#a7becd" : colors[n.type] || "#a7becd";
      context.globalAlpha = selected && !active ? .35 : .9;
      context.beginPath(); context.arc(x,y,r,0,Math.PI*2); context.fill();
    }
    context.globalAlpha = 1;
    if (selected || hovered || transform.k > 3) {
      const labels = selected ? visible.filter(n => adjacentNodes.has(n.id) || n === selected) :
        hovered ? [hovered] : visible.slice(0,150);
      context.font = "10px sans-serif";
      for (const n of labels) {
        const [x,y] = position(n);
        if (x<0 || y<0 || x>width-15 || y>height-8) continue;
        context.fillStyle = "#b6cee4"; context.strokeStyle = "#081929"; context.lineWidth = 3;
        context.strokeText(n.title,x+6,y+3); context.fillText(n.title,x+6,y+3);
      }
    }
  }
  function hit(event) {
    const r = canvas.getBoundingClientRect();
    const [x,y] = transform.invert([event.clientX-r.left,event.clientY-r.top]);
    const n = tree.find(x,y,Math.max(6,7/transform.k));
    return n && match(n) ? n : null;
  }
  canvas.addEventListener("pointerdown",e => { drag={x:e.clientX,y:e.clientY}; canvas.classList.add("dragging"); });
  canvas.addEventListener("pointerup",e => {
    if (drag && Math.hypot(e.clientX-drag.x,e.clientY-drag.y)<4) {
      const n = hit(e); setSelection(n?.id);
      if (n) openItem("card",n.id);
    }
    drag=null; canvas.classList.remove("dragging");
  });
  canvas.addEventListener("pointercancel",() => { drag=null; canvas.classList.remove("dragging"); });
  window.addEventListener("pointerup",() => { drag=null; canvas.classList.remove("dragging"); });
  canvas.addEventListener("pointermove",e => {
    hovered=drag ? null : hit(e);
    const tip=$("#tooltip"); tip.hidden=!hovered;
    if (hovered) {
      tip.textContent=hovered.title + " · " + typeLabel(hovered.type);
      const r=canvas.getBoundingClientRect();
      tip.style.left=Math.min(e.clientX-r.left+13,Math.max(0,width-240))+"px";
      tip.style.top=Math.max(0,e.clientY-r.top-25)+"px";
    }
    queuePaint();
  });
  canvas.addEventListener("pointerleave",() => { hovered=null; $("#tooltip").hidden=true; queuePaint(); });
  canvas.addEventListener("keydown",e => {
    const step=40;
    if (["ArrowLeft","ArrowRight","ArrowUp","ArrowDown"].includes(e.key)) {
      e.preventDefault();
      const x=e.key==="ArrowLeft"?step:e.key==="ArrowRight"?-step:0;
      const y=e.key==="ArrowUp"?step:e.key==="ArrowDown"?-step:0;
      d3.select(canvas).call(zoom.translateBy,x/transform.k,y/transform.k);
    }
    if (e.key==="+" || e.key==="=") d3.select(canvas).call(zoom.scaleBy,1.25);
    if (e.key==="-") d3.select(canvas).call(zoom.scaleBy,.8);
    if (e.key==="0") fit();
    if (e.key==="Escape") setSelection(null);
  });
  function closeDetail() {
    detail.hidden=true; history=[];
    if (focusBeforeDetail?.isConnected) focusBeforeDetail.focus({preventScroll:true});
  }
  function openItem(kind,id,remember=true) {
    if (remember) history.push([kind,id]);
    if (detail.hidden) focusBeforeDetail=document.activeElement;
    $("#back").hidden=history.length<2;
    let html="";
    if (kind==="card") {
      const n=nodeById.get(id); if (!n) return;
      setSelection(id);
      html='<div class="meta">'+escape(typeLabel(n.type))+' · '+escape(n.status==="source_backed"?"原书支持":n.status || "待核")+'</div><h2 id="detail-title">'+escape(n.title)+'</h2><p class="en">'+escape(n.en)+'</p><h3>知识陈述与证据</h3>';
      for (const c of n.claims || []) {
        html+='<p>'+escape(c.zh)+'</p><p class="en">'+escape(c.en)+'</p><blockquote>'+escape(c.quote)+'</blockquote><div class="evidence-label">'+escape(sourceTitle(c.source))+'</div>'+action("page",c.source+"@"+c.page,span(c));
      }
      const edges=relationIndex.get(id);
      if (edges.length) html+='<h3>邻接关系</h3>'+edges.map(relationHTML).join("");
      if (n.topics?.length) {
        html+='<h3>研究主题</h3>'+n.topics.map(t => action("topic",t,data.topics.find(x=>x.id===t)?.title || t)).join("");
      }
      if (n.path) {
        const path="03-knowledge/"+encodeURI(n.path);
        html+='<p><a href="https://github.com/ym2573893-web/zhishiku-zuoye/blob/main/'+path+'" target="_blank" rel="noopener">完整知识卡 ↗</a></p>';
      }
    } else if (kind==="edge") {
      const e=edgeById.get(id); if (!e) return;
      html='<h2 id="detail-title">关系证据</h2>'+relationHTML(e);
    } else if (kind==="page") {
      const [sid,p]=id.split("@"),page=Number(p),s=data.sources[sid];
      if (!s) return;
      html='<div class="meta">'+escape(s.title)+'</div><h2 id="detail-title">PDF 第 '+page+' 页</h2>';
      const local=window.PAGES?.[sid]?.filter(b=>b.p===page);
      if (local) {
        html+=local.map(b=>'<small>B'+b.b+'</small><p>'+escape(b.t)+'</p>').join("");
        const up="../";
        html+='<p><a href="'+up+encodeURI(s.pdf)+'#page='+page+'">查看本机 PDF 第 '+page+' 页 ↗</a></p>';
      } else {
        const quotes=new Map();
        for (const n of nodes) for (const c of n.claims || []) {
          if (c.source===sid && c.page===page) quotes.set(c.block,c.quote);
        }
        html+=[...quotes].map(([b,q])=>'<small>B'+b+'</small><blockquote>'+escape(q)+'</blockquote>').join("") || "<p>该页已登记，完整转写可在本机知识库中阅读。</p>";
      }
      if (page>1) html+=action("page",sid+"@"+(page-1),"上一页");
      if (page<s.pages) html+=action("page",sid+"@"+(page+1),"下一页");
    } else if (kind==="topic") {
      const t=data.topics?.find(t=>t.id===id); if (!t) return;
      html='<div class="meta">研究主题</div><h2 id="detail-title">'+escape(t.title)+'</h2><p>'+escape(t.question)+'</p><h3>研究边界</h3><p>'+escape(t.boundary)+'</p><h3>知识元</h3>'+t.members.map(m=>action("card",m.id,nodeById.get(m.id)?.title || m.id)).join("");
    }
    article.innerHTML=html; detail.hidden=false; detail.scrollTop=0;
  }
  function relationHTML(e) {
    let html='<div class="relation"><div class="meta '+(e.kind==="inferred"?"inferred-label":"")+'">'+(e.kind==="inferred"?"规则推断":"显式关系")+'</div><p>'+
      action("card",e.a,nodeById.get(e.a)?.title || e.a)+' → '+escape(e.label || e.p)+' → '+action("card",e.b,nodeById.get(e.b)?.title || e.b)+'</p>';
    if (e.kind==="inferred") {
      html+='<p>规则 · '+escape(e.rule)+'</p><p>'+escape(e.reason)+'</p>'+e.premises.map(id=>action("edge",id,"前提 "+id)).join("");
    } else {
      html+='<blockquote>'+escape(e.quote)+'</blockquote><small>'+escape(sourceTitle(e.source))+' · '+span(e)+'</small>';
    }
    return html+"</div>";
  }
  $("#types").addEventListener("click",e => {
    const b=e.target.closest("button[data-type]"); if (!b) return;
    filterType=b.dataset.type; filter(); closeDetail();
  });
  $("#search").addEventListener("input",e => {
    clearTimeout(searchTimer);
    searchTimer=setTimeout(() => { query=e.target.value.trim(); filter(); },90);
  });
  $("#search").addEventListener("keydown",e => {
    if (e.key==="Enter") {
      clearTimeout(searchTimer); query=e.target.value.trim(); filter();
      if (visible.length) { $("#matches").hidden=true; openItem("card",visible[0].id); }
    }
    if (e.key==="Escape") $("#matches").hidden=true;
  });
  document.addEventListener("click",e => {
    const b=e.target.closest("[data-action]");
    if (b) {
      if (b.dataset.action==="select") { $("#matches").hidden=true; openItem("card",b.dataset.id); }
      else openItem(b.dataset.action,b.dataset.id);
    } else if (!e.target.closest("#matches,#search")) $("#matches").hidden=true;
  });
  document.addEventListener("keydown",e => { if (e.key==="Escape") { closeDetail(); $("#matches").hidden=true; } });
  $("#close").onclick=closeDetail;
  $("#back").onclick=() => { if (history.length>1) { history.pop(); openItem(...history.at(-1),false); } };
  $("#inspect").onclick=() => { if (selected) openItem("card",selected.id); };
  $("#unselect").onclick=() => { setSelection(null); closeDetail(); };
  $("#clear").onclick=() => {
    clearTimeout(searchTimer); query=filterType=""; $("#search").value="";
    setSelection(null); closeDetail(); filter(); fit(); $("#types").scrollTop=0;
  };
  $("#out").onclick=() => d3.select(canvas).call(zoom.scaleBy,.8);
  $("#in").onclick=() => d3.select(canvas).call(zoom.scaleBy,1.25);
  $("#fit").onclick=fit;
  filter();
  resize();
  paint();
  new ResizeObserver(resize).observe(canvas);
  if (location.protocol==="file:" || ["localhost","127.0.0.1"].includes(location.hostname)) {
    const script=document.createElement("script"); script.src="local-sources/fulltext.js"; document.head.append(script);
  }
  // Read-only access to counts helps auditing downloaded, standalone and hosted copies.
  window.atlasView = Object.freeze({
    metrics:Object.freeze(metrics),
    get visibleCount() { return visible.length; },
    get visibleRelationCount() { return visibleEdges.length; },
    get selectedId() { return selected?.id ?? null; },
    get scale() { return transform.k; },
    get paintCount() { return paintCount; }
  });
})();