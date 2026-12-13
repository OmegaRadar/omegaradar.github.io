'use strict';
const $ = id => document.getElementById(id);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const safe = v => {try{const u=new URL(v);return ['https:','http:'].includes(u.protocol)?esc(u.href):''}catch{return ''}};
const fmt = new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Sao_Paulo',day:'2-digit',month:'2-digit',year:'numeric'});
const stamps = new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Sao_Paulo',dateStyle:'short',timeStyle:'short'});
const dateKey = d => new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Sao_Paulo'}).format(d);
const today = dateKey(new Date());
const plus = n=>{let d=new Date(today+'T12:00:00Z');d.setUTCDate(d.getUTCDate()+n);return d.toISOString().slice(0,10)};
const isDate = x=>typeof x==='string' && /^\d{4}-\d{2}-\d{2}$/.test(x);
const radarStart = plus(-30);
function eventEnd(e){
 if(!isDate(e.date))return null;
 if(e.precision==='year')return e.date.slice(0,4)+'-12-31';
 if(e.precision==='month'){const [y,m]=e.date.split('-').map(Number);return new Date(Date.UTC(y,m,0)).toISOString().slice(0,10)}
 return e.date;
}
function inRadar(e){const end=eventEnd(e);return !!end&&end>=radarStart}

const dateLabel=(d,p='day')=>{
 if(!d)return 'Por definir';
 if(p==='year')return d.slice(0,4)+' (aprox.)';
 if(p==='month'){let v=new Date(d.slice(0,7)+'-15T12:00:00Z');return v.toLocaleDateString('pt-BR',{month:'long',year:'numeric',timeZone:'UTC'})+' (aprox.)'}
 return isDate(d)?d.split('-').reverse().join('/'):String(d);
};
const timeLabel=t=>t?t+' (Brasília)':'Por definir';
const kinds={cinema:'Cinema',digital:'Digital',streaming:'Streaming',series:'Série',tv:'TV',release:'Estreia · modalidade por definir'};
const statuses={confirmada:['Confirmada','confirmed'],prevista:['Prevista','predicted'],por_definir:['Por definir','unknown']};
let items=[],changes=[],feeds=[],sourceState={},tab='all',view='cards',page=24;
let favorites=new Set();
try{favorites=new Set(JSON.parse(localStorage.getItem('omegaradar-favorites')||'[]'))}catch{}
function norm(v){return String(v||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim()}
function distance(a,b){let prev=Array.from({length:b.length+1},(_,i)=>i);for(let i=1;i<=a.length;i++){let row=[i];for(let j=1;j<=b.length;j++)row[j]=Math.min(row[j-1]+1,prev[j]+1,prev[j-1]+(a[i-1]===b[j-1]?0:1));prev=row}return prev[b.length]}
function searchMatch(item,q){q=norm(q);if(!q)return true;const text=norm([item.title,item.original_title,...(item.title_aliases||[]),item.year, ...item.seasons.flatMap(s=>s.episodes.map(e=>e.title+' '+(e.title_original||'')))].join(' '));if(text.includes(q))return true;const words=text.split(' ');return q.split(' ').every(w=>words.some(x=>x.includes(w)||(w.length>=4&&Math.abs(x.length-w.length)<=2&&distance(x,w)<= (w.length>=7?2:1))))}
const regionText = r=>r==='BR'?'Brasil':r==='GLOBAL'?'Global · Brasil não confirmado':r?'Internacional · '+r:'Internacional · região não informada';
function badges(e){const st=statuses[e.status]||statuses[e.date?'prevista':'por_definir'];return '<span class="badge '+st[1]+'">'+st[0]+'</span><span class="badge '+(e.region==='BR'?'br':'intl')+'">'+esc(regionText(e.region))+'</span>'}
const unique = (xs,key)=>Array.from(new Map(xs.map(x=>[key(x),x])).values());
function mergeFeeds(input){
 const byKey=new Map();
 // Identidades IMDb/Wikidata primeiro; para fontes complementares, títulos exatos e ano compatível.
 const basic=x=>[x.title,x.original_title,...(x.title_aliases||[])].filter(Boolean).map(t=>norm(t).replace(/ o filme$/,''));
 const titleRank=x=>Number.isInteger(x.title_priority)?x.title_priority:x.title_localized?70:x.source==='TMDB'?30:20;
 const titleAliases=(...values)=>unique(values.flat().filter(v=>typeof v==='string'&&v.trim()),v=>v.toLocaleLowerCase('pt-BR')).slice(0,35);
 const supp=x=>x.linked.some(id=>/^rss_|^wikipedia:|^bootstrap:|^announcement:/.test(id));
 const sourceRank=x=>x.source==='TMDB'?5:x.title_localized?4:x.source==='TVmaze'?3:1;
 for(const feed of input)for(const raw of feed.items||[]){
  if(!raw.id||!raw.title)continue;
  const x={...raw,seasons:raw.seasons||[],releases:raw.releases||[],availability:raw.availability||[],linked:[raw.id],sources:[{name:raw.source||feed.source,url:raw.url}]};
  x.title_aliases=titleAliases(x.title,x.original_title,x.title_aliases||[]);
  if(x.title_source&&x.title_source_url)x.sources=unique([...x.sources,{name:x.title_source,url:x.title_source_url}],a=>a.url);
  let key=x.imdb?x.kind+':'+x.imdb:x.tmdb_id?x.kind+':tmdb:'+x.tmdb_id:x.wikidata_id?x.kind+':'+x.wikidata_id:x.id;
  if(!byKey.has(key)){
    const matches=[...byKey].filter(([k,y])=>x.kind===y.kind &&
      ((x.imdb&&x.imdb===y.imdb)||(x.tmdb_id&&x.tmdb_id===y.tmdb_id&&!(x.imdb&&y.imdb&&x.imdb!==y.imdb))||(x.wikidata_id&&x.wikidata_id===y.wikidata_id)||
      ((supp(x)||supp(y)) && x.source!==y.source && !(x.imdb&&y.imdb&&x.imdb!==y.imdb)
      && !(x.wikidata_id&&y.wikidata_id&&x.wikidata_id!==y.wikidata_id)
      && !(x.tmdb_id&&y.tmdb_id&&x.tmdb_id!==y.tmdb_id)
      && (x.kind==='movie'?(x.year&&y.year&&String(x.year)===String(y.year)):(!x.year||!y.year||String(x.year)===String(y.year)))
      && basic(x).some(t=>t.length>=5&&basic(y).includes(t)))));
    if(matches.length===1)key=matches[0][0];
  }
  if(!byKey.has(key)){byKey.set(key,x);continue}
  const p=byKey.get(key);const preferred=sourceRank(x)>sourceRank(p)?x:p;
  const named=titleRank(x)>titleRank(p)?x:titleRank(x)<titleRank(p)?p:preferred;
  const original=x.original_title_verified?x:p.original_title_verified?p:preferred;
  const m={...p,...preferred,imdb:p.imdb||x.imdb,tmdb_id:p.tmdb_id||x.tmdb_id,wikidata_id:p.wikidata_id||x.wikidata_id,linked:[...p.linked,...x.linked],sources:unique([...p.sources,...x.sources],a=>a.url),
    title:named.title,title_priority:titleRank(named),title_localized:titleRank(named)>=70,title_source:named.title_source,title_source_url:named.title_source_url,
    original_title:original.original_title||named.original_title,original_title_verified:!!original.original_title_verified,
    title_aliases:titleAliases(named.title,p.title,x.title,p.original_title,x.original_title,p.title_aliases||[],x.title_aliases||[]),
    poster:preferred.poster||p.poster||x.poster, synopsis:preferred.synopsis||p.synopsis||x.synopsis,
    trailer:preferred.trailer||p.trailer||x.trailer, duration:preferred.duration||p.duration||x.duration,
    platform:p.platform||x.platform, platform_region:p.platform_region||x.platform_region,
    tracked:!!(p.tracked||x.tracked),
    availability:unique([...p.availability,...x.availability],a=>a.name+':'+a.mode)};
  m.releases=unique([...p.releases,...x.releases],e=>[e.kind,e.region,e.provider,e.date,e.season,e.source].join(':'));
  const ss=new Map();
  for(const s of [...p.seasons,...x.seasons]){
   if(!ss.has(s.number)){ss.set(s.number,{...s,episodes:[...s.episodes]});continue}
   const old=ss.get(s.number), epMap=new Map();
   for(const e of [...old.episodes,...s.episodes]){
    if(!epMap.has(e.number))epMap.set(e.number,{...e,alternatives:[]});
    else{
      const prev=epMap.get(e.number);const timing=e.source==='TVmaze'?e:prev.source==='TVmaze'?prev:e;
      const localized=e.source==='TMDB'?e:prev.source==='TMDB'?prev:e;
      let alts=[...(prev.alternatives||[])];
      if(prev.date!==e.date || prev.region!==e.region || prev.provider!==e.provider)alts.push(timing===e?prev:e);
      epMap.set(e.number,{...timing,title:localized.title||timing.title,title_language:localized.title?localized.title_language:timing.title_language,duration:localized.duration||timing.duration,alternatives:alts});
    }
   }
   ss.set(s.number,{...old,...s,total:s.total||old.total,schedule_complete:s.schedule_complete||old.schedule_complete,episodes:[...epMap.values()].sort((a,b)=>a.number-b.number)});
  }
  m.seasons=[...ss.values()].sort((a,b)=>a.number-b.number);
  byKey.set(key,m);
 }
 return [...byKey.values()];
}
function allEvents(item){
 const events=item.releases.map(e=>({...e,label:e.season?'Temporada '+e.season+' · '+(kinds[e.kind]||'Estreia'):kinds[e.kind]||'Estreia',item}));
 for(const s of item.seasons){
   for(const ep of s.episodes){
     const label='T'+String(s.number).padStart(2,'0')+'E'+String(ep.number).padStart(2,'0');
     for(const e of [ep,...(ep.alternatives||[])])events.push({...e,label,season:s.number,episode:e.number,episodeTitle:ep.title,item});
   }
   if(!s.episodes.length&&!events.some(e=>e.season===s.number))events.push({item,label:'Temporada '+s.number,season:s.number,kind:'series',date:s.premiere||null,region:null,status:s.premiere?'prevista':'por_definir',source:item.source});
 }
 if(item.kind==='series'&&!events.some(e=>e.region==='BR'))events.push({item,label:'Estreia no Brasil',date:null,region:'BR',kind:events.some(e=>e.kind==='streaming')?'streaming':'series',status:'por_definir',provider:null,source:item.source});
 if(item.kind==='movie'&&!events.some(e=>e.region==='BR'))events.push({item,label:'Estreia no Brasil',date:null,region:'BR',kind:'release',status:'por_definir',source:item.source});
 if(!events.length)events.push({item,label:'Estreia',date:null,region:'BR',kind:item.kind==='movie'?'cinema':'series',status:'por_definir'});
 return unique(events,e=>[e.label,e.kind,e.region,e.date,e.time_br,e.provider,e.season].join(':'));
}
// Dados antigos podem permanecer no cache até a próxima coleta. Não deixar
// um filme entrar no catálogo por datas históricas ou placeholders artificiais.
function isRadarItem(item){
 if(item.kind!=='movie'||item.tracked)return true;
 const events=allEvents(item), dated=events.filter(e=>isDate(e.date));
 return !dated.length||dated.some(inRadar)||item.releases.some(r=>!r.date&&r.source&&r.source!=='TMDB'&&r.status==='por_definir');
}
function eventMatches(e,item){
 const region=$('region').value,certainty=$('certainty').value,platform=$('platform').value,period=$('period').value;
 if(tab==='movie'&&item.kind!=='movie'||tab==='series'&&item.kind!=='series'||tab==='favorites'&&!isFav(item))return false;
 if(tab==='cinema'&&e.kind!=='cinema')return false;
 // A platform's current availability is not an announced streaming date.
 if(tab==='streaming'&&e.kind!=='streaming'&&!(e.kind==='series'&&item.availability.some(a=>['Assinatura','Gratuito','Com anúncios'].includes(a.mode))))return false;
 if(region==='BR'&&e.region!=='BR'||region==='INT'&&e.region==='BR')return false;
 if(certainty!=='all'&&(e.status||'por_definir')!==certainty)return false;
 if(platform!=='all'&&norm(e.provider)!==platform&&!item.availability.some(a=>norm(a.name)===platform))return false;
 if(period==='unknown')return !e.date;
 if(!e.date)return period==='all';
 if(!inRadar(e))return false;
 const end=eventEnd(e);
 if(period==='all')return true;
 if(period==='upcoming')return end>=today;
 if(period==='week')return end>=today&&e.date<=plus(7);
 if(period==='recent')return end>=radarStart&&e.date<today;
 return true;
}
// Em "Todas as datas", destacar a próxima data, depois as recentes e as indefinidas.
const eventRank=e=>!e.date?2:eventEnd(e)>=today?0:1;
const regionRank=e=>e.region==='BR'?0:1;
const compareDate=(a,b)=>(a.date||'9999').localeCompare(b.date||'9999');
function orderEvent(a,b){
 const periodOrder=$('period').value==='all'?eventRank(a)-eventRank(b):0;
 const dateOrder=compareDate(a,b);
 const regionOrder=regionRank(a)-regionRank(b);
 // As opções "Todas" incluem exatamente os mesmos títulos. Só a ordem muda.
 // Na ordem cronológica, Brasil desempata datas iguais.
 const priority=$('region').value==='br_first'?regionOrder||dateOrder:dateOrder||regionOrder;
 return periodOrder||priority||(a.time_br||'99:99').localeCompare(b.time_br||'99:99');
}
function isFav(x){return favorites.has(x.id)||x.linked.some(id=>favorites.has(id))}
function toggleFav(x){if(isFav(x)){for(const id of x.linked)favorites.delete(id);favorites.delete(x.id)}else favorites.add(x.id);try{localStorage.setItem('omegaradar-favorites',JSON.stringify([...favorites]))}catch{}}
function filtered(){
 return items.filter(x=>isRadarItem(x)&&searchMatch(x,$('search').value)).map(x=>({item:x,events:allEvents(x).filter(e=>eventMatches(e,x)).sort(orderEvent)})).filter(x=>x.events.length).sort((a,b)=>orderEvent(a.events[0],b.events[0])||a.item.title.localeCompare(b.item.title,'pt-BR'));
}
function sourceLink(e){return safe(e.url)?'<a class="source-link" href="'+safe(e.url)+'" target="_blank" rel="noopener noreferrer">'+esc(e.source||'Fonte')+' ↗</a>':esc(e.source||'Por definir')}
function posterHtml(x,cls=''){return safe(x.poster)?'<img '+(cls?'class="'+cls+'" ':'')+'src="'+safe(x.poster)+'" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer">':''}
function card({item:x,events}){
 const e=events[0],season=x.seasons.find(s=>s.number===e.season),fav=isFav(x);
 let detail=e.label.startsWith('T')&&e.episode!==undefined?e.label+(e.episodeTitle?' · '+e.episodeTitle:''):e.label;
 return '<article class="media-card"><div class="poster"><span class="fallback-icon">'+(x.kind==='movie'?'▰':'▤')+'</span>'+posterHtml(x)+'<button class="favorite '+(fav?'on':'')+'" data-favorite="'+esc(x.id)+'" aria-label="'+(fav?'Remover de':'Adicionar aos')+' favoritos" aria-pressed="'+fav+'">'+(fav?'♥':'♡')+'</button></div><div class="card-body"><div class="badges"><span class="badge kind">'+(x.kind==='movie'?'Filme':'Série')+'</span>'+badges(e)+'</div><h3 class="card-title">'+esc(x.title)+'</h3>'+(x.original_title&&x.original_title!==x.title?'<div class="original">'+esc(x.original_title)+'</div>':'')+'<div class="date-line">'+esc(dateLabel(e.date,e.precision))+'</div><div class="meta">'+esc(detail)+' · '+esc(e.provider||kinds[e.kind]||'Por definir')+'</div>'+(x.kind==='series'?'<div class="meta">Horário: '+esc(timeLabel(e.time_br))+' · '+(season?.total?season.total+' episódios':'Total: por definir')+'</div>':'<div class="meta">Duração: '+esc(x.duration?x.duration+' min':'Por definir')+'</div>')+'<button class="card-button" data-open="'+esc(x.id)+'">Ver detalhes →</button></div></article>';
}
function empty(){return '<div class="empty"><strong>Nenhum resultado neste filtro</strong>Altere os filtros, pesquise outro título ou consulte as datas por definir.</div>'}
function agenda(filteredItems){
 const events=filteredItems.flatMap(x=>x.events).sort((a,b)=>(a.date||'9999').localeCompare(b.date||'9999')||orderEvent(a,b));
 const groups=new Map();for(const e of events.slice(0,page*3)){const key=e.date?dateLabel(e.date,e.precision):'Por definir';if(!groups.has(key))groups.set(key,[]);groups.get(key).push(e)}
 $('more').hidden=events.length<=page*3;
 return [...groups].map(([d,es])=>'<div class="day-group"><div class="day-head">'+esc(d)+'</div>'+es.map(e=>'<div class="event-row"><div class="event-text"><div class="event-title">'+esc(e.item.title)+' · '+esc(e.label)+'</div><div class="meta">'+esc(e.provider||kinds[e.kind]||'Por definir')+' · '+esc(timeLabel(e.time_br))+'</div><div class="badges">'+badges(e)+'</div></div><button data-open="'+esc(e.item.id)+'">Detalhes</button></div>').join('')+'</div>').join('');
}
function showChanges(){
 const list=changes.filter(c=>{const x=items.find(i=>i.linked.includes(c.id));return !x||searchMatch(x,$('search').value)}).sort((a,b)=>b.detected_at.localeCompare(a.detected_at));
 $('results-count').textContent=list.length+' alterações identificadas (últimos 30 dias)';
 $('results').className='changes-list';
 $('results').innerHTML=list.length?list.slice(0,page).map(c=>{const x=items.find(i=>i.linked.includes(c.id));return '<div class="change-item"><div><strong>'+esc(x?.title||c.title)+'</strong><div class="meta">'+esc(c.event.replaceAll(':null','').replaceAll(':None',''))+' · '+esc(stamps.format(new Date(c.detected_at)))+'</div><div><del>'+esc(dateLabel(c.previous[0],["day","month","year"].includes(c.previous[1])?c.previous[1]:"day"))+(c.previous[1]&&/^\d\d:\d\d$/.test(c.previous[1])?' '+esc(c.previous[1]):'')+'</del> → <b>'+esc(dateLabel(c.current[0],["day","month","year"].includes(c.current[1])?c.current[1]:"day"))+(c.current[1]&&/^\d\d:\d\d$/.test(c.current[1])?' '+esc(c.current[1]):'')+'</b></div></div>'+(x?'<button data-open="'+esc(x.id)+'">Detalhes</button>':'')+'</div>'}).join(''):'<div class="empty"><strong>Nenhuma alteração registrada</strong>O histórico aparece quando as fontes modificam datas ou horários.</div>';
 $('more').hidden=list.length<=page;
}
function render(){
 if(view==='changes'){showChanges();return}
 const list=filtered();$('results-count').textContent=list.length+' '+(list.length===1?'título encontrado':'títulos encontrados');
 $('results').className=view==='cards'?'cards':'agenda';
 $('results').innerHTML=list.length?(view==='cards'?list.slice(0,page).map(card).join(''):agenda(list)):empty();
 if(view==='cards'||!list.length)$('more').hidden=list.length<=page;
}
function relRow(e){return '<tr><td>'+esc(e.label||kinds[e.kind]||'Estreia')+'</td><td>'+esc(dateLabel(e.date,e.precision))+(e.note?'<div class="meta">'+esc(e.note)+'</div>':'')+'</td><td>'+esc(e.provider||'Por definir')+'</td><td><div class="badges">'+badges(e)+'</div></td><td>'+sourceLink(e)+'</td></tr>'}
function epRow(e){return '<tr><td>'+esc(e.number)+'</td><td>'+esc(e.title||'Por definir')+(e.title_language==='automatic'?' <span class="badge">Tradução automática</span>':e.title_language==='original'&&e.title?'<div class="meta">Título na fonte</div>':'')+(e.title_original?'<div class="meta">'+esc(e.title_original)+'</div>':'')+'</td><td>'+esc(dateLabel(e.date))+'<div class="meta">'+esc(regionText(e.region))+'</div></td><td>'+esc(timeLabel(e.time_br))+'</td><td>'+esc(e.duration?e.duration+' min':'Por definir')+'</td><td>'+esc(e.provider||'Por definir')+'<div class="badges">'+badges(e)+'</div>'+sourceLink(e)+(e.alternatives||[]).map(a=>'<div class="meta">Outra fonte: '+esc(dateLabel(a.date))+' · '+esc(regionText(a.region))+' '+sourceLink(a)+'</div>').join('')+'</td></tr>'}
function openDetail(x){
 const releases=allEvents(x).filter(e=>e.episode===undefined&&(x.kind!=='movie'||!e.date||inRadar(e)));
 const sources=x.sources.map(s=>safe(s.url)?'<a href="'+safe(s.url)+'" target="_blank" rel="noopener noreferrer">'+esc(s.name)+' ↗</a>':'').join('');
 const trailer=safe(x.trailer)?'<a href="'+safe(x.trailer)+'" target="_blank" rel="noopener noreferrer">▶ Trailer ↗</a>':'<span class="badge">Trailer: por definir</span>';
 $('detail-content').innerHTML='<div class="detail-lead">'+posterHtml(x,'detail-poster')+'<div><div class="badges"><span class="badge kind">'+(x.kind==='movie'?'Filme':'Série')+'</span>'+(x.year?'<span class="badge">'+esc(x.year)+'</span>':'')+'</div><h2>'+esc(x.title)+'</h2>'+(x.original_title!==x.title?'<div class="meta">'+esc(x.original_title)+'</div>':'')+'<p>'+esc(x.synopsis||'Sinopse em português: por definir.')+'</p>'+(x.synopsis&&x.summary_language==='automatic'?'<div class="meta">Sinopse traduzida automaticamente</div>':'')+'<p>Duração'+(x.kind==='series'?' média':'')+': '+esc(x.duration?x.duration+' min':'Por definir')+'</p><div class="detail-links">'+trailer+sources+'</div></div></div>'+
 (releases.length?'<section class="detail-section"><h3>Datas de lançamento</h3><div class="table-wrap"><table class="detail-table"><thead><tr><th>Tipo</th><th>Data</th><th>Plataforma</th><th>Situação e região</th><th>Fonte</th></tr></thead><tbody>'+releases.map(relRow).join('')+'</tbody></table></div></section>':'')+
 '<section class="detail-section"><h3>Onde assistir no Brasil (disponibilidade atual)</h3>'+(x.availability.length?'<div class="badges">'+x.availability.map(a=>safe(a.url)?'<a class="badge" href="'+safe(a.url)+'" target="_blank" rel="noopener noreferrer">'+esc(a.name+' · '+a.mode)+'</a>':'<span class="badge">'+esc(a.name+' · '+a.mode)+'</span>').join('')+'</div><p class="meta">JustWatch via TMDB. Disponibilidade atual, não indica a data de estreia.</p>':'<p class="muted">Por definir. A plataforma de origem não garante disponibilidade no Brasil.</p>')+'</section>'+
 (x.kind==='series'?'<section class="detail-section"><h3>Cronograma de episódios</h3><p class="meta">Horários em Brasília, quando publicados. Datas de outras regiões são identificadas; os episódios conhecidos não necessariamente correspondem ao total anunciado.</p>'+(x.seasons.length?x.seasons.map(s=>'<div class="season"><h4>Temporada '+esc(s.number)+' · '+(s.total?esc(s.total)+' episódios anunciados':'Total: por definir')+'</h4><div class="meta">'+s.episodes.length+' episódios cadastrados'+(s.schedule_complete?'':' · agenda parcial')+'</div>'+(s.episodes.length?'<div class="table-wrap"><table class="detail-table"><thead><tr><th>Ep.</th><th>Nome</th><th>Data</th><th>Horário</th><th>Duração</th><th>Plataforma / fonte</th></tr></thead><tbody>'+s.episodes.map(epRow).join('')+'</tbody></table></div>':'<p>Por definir.</p>')+'</div>').join(''):'<p>Por definir.</p>')+'</section>':'');
 $('detail').showModal();$('detail').scrollTop=0;
 attachImageFallback($('detail-content'));
}
function attachImageFallback(root){root.querySelectorAll('img').forEach(img=>{img.onerror=()=>img.style.display='none';if(img.complete&&!img.naturalWidth)img.style.display='none'})}
function setView(v){view=v;for(const [id,value] of [['view-cards','cards'],['view-calendar','calendar'],['view-changes','changes']]){$(id).classList.toggle('active',v===value);$(id).setAttribute('aria-pressed',v===value)}page=24;render()}
function setTab(t){tab=t;document.querySelectorAll('.tab').forEach(b=>{b.classList.toggle('active',b.dataset.tab===t);b.setAttribute('aria-pressed',b.dataset.tab===t)});page=24;if(view==='changes')setView('cards');else render()}
$('results').addEventListener('click',e=>{const btn=e.target.closest('button');if(!btn)return;const item=items.find(x=>x.id===(btn.dataset.open||btn.dataset.favorite));if(item){if(btn.dataset.favorite){toggleFav(item);render()}else openDetail(item)}});
$('close-detail').addEventListener('click',()=>$('detail').close());
$('detail').addEventListener('click',e=>{if(e.target===$('detail'))$('detail').close()});
document.querySelectorAll('.tab').forEach(b=>b.addEventListener('click',()=>setTab(b.dataset.tab)));
for(const [i,v] of [['view-cards','cards'],['view-calendar','calendar'],['view-changes','changes']])$(i).addEventListener('click',()=>setView(v));
for(const id of ['region','period','certainty','platform'])$(id).addEventListener('change',()=>{page=24;if(view==='changes')setView('cards');else render()});
let searchTimer;
$('search').addEventListener('input',()=>{clearTimeout(searchTimer);searchTimer=setTimeout(()=>{page=24;render()},180)});
$('search').addEventListener('keydown',e=>{if(e.key==='Enter'){clearTimeout(searchTimer);page=24;render()}});
$('reset').addEventListener('click',()=>{$('search').value='';$('region').value='all';$('period').value='upcoming';$('certainty').value='all';$('platform').value='all';setTab('all');setView('cards')});
$('more').addEventListener('click',()=>{page+=24;render()});
new MutationObserver(()=>attachImageFallback($('results'))).observe($('results'),{childList:true});
async function fetchJSON(file){const r=await fetch('data/'+file+'.json',{cache:'no-cache'});if(!r.ok)throw new Error(file);return r.json()}
async function start(){
 const names=['tvmaze','tmdb','announcements','wikipedia','rss_cinema','rss_jbox','rss_ann','rss_animeuk'];
 const fetched=await Promise.allSettled([...names,'status'].map(fetchJSON));
 feeds=fetched.slice(0,names.length).filter(x=>x.status==='fulfilled').map(x=>x.value);
 sourceState=fetched[names.length].status==='fulfilled'?fetched[names.length].value:{};
 const tmdbActive=feeds.some(f=>f.source==='tmdb'&&f.updated_at);
 items=mergeFeeds(feeds.map(f=>({...f,items:(f.items||[]).filter(x=>(!x.expires_at||x.expires_at>=today)&&(!x.bootstrap||!tmdbActive))}))).filter(isRadarItem);changes=feeds.flatMap(f=>f.changes||[]);
 $('count-movies').textContent=items.filter(x=>x.kind==='movie').length;
 $('count-series').textContent=items.filter(x=>x.kind==='series').length;
 $('count-week').textContent=items.flatMap(allEvents).filter(e=>e.date>=today&&e.date<=plus(7)).length;
 const updated=feeds.filter(x=>x.source!=='announcements').map(x=>x.updated_at).filter(Boolean).sort().pop();
 $('update-line').textContent=updated?'Última coleta disponível: '+stamps.format(new Date(updated))+' (Brasília)':'Aguardando primeira coleta de dados';
 let notes=[];
 if(!feeds.some(f=>f.source==='tmdb'&&f.updated_at))notes.push('TMDB ainda não configurado. TVmaze, RSS e Wikipédia/Wikidata continuam ativos; capas, catálogo TMDB e disponibilidade via JustWatch aguardam o token.');
 if(Object.values(sourceState.sources||{}).some(s=>s.state==='error'))notes.push('Uma fonte está temporariamente indisponível; a última coleta válida foi mantida.');
 if(updated&&Date.now()-new Date(updated).getTime()>36*3600000)notes.push('A última atualização tem mais de 36 horas. As datas podem estar desatualizadas.');
 if(!items.length)notes.push('Não foi possível obter o catálogo. Aguarde a primeira coleta ou recarregue a página.');
 if(notes.length){$('notice').textContent=notes.join(' ');$('notice').hidden=false}
 $('source-states').textContent=Object.entries(sourceState.sources||{}).map(([name,s])=>({tvmaze:'TVmaze',tmdb:'TMDB',wikipedia:'Wikipédia/Wikidata',rss_cinema:'Cinema e Afins',rss_jbox:'JBox',rss_ann:'Anime News Network',rss_animeuk:'Anime UK News'}[name]||name)+': '+(s.state==='ok'?'atualizado':s.state==='not_configured'?'aguardando configuração':'falha temporária')+(s.last_success?' · '+stamps.format(new Date(s.last_success)):'')).join(' | ');
 const platforms=unique(items.flatMap(x=>[...x.availability.map(a=>({name:a.name})),...allEvents(x).filter(e=>e.provider).map(e=>({name:e.provider}))]),p=>norm(p.name)).sort((a,b)=>a.name.localeCompare(b.name,'pt-BR'));
 for(const p of platforms){const opt=document.createElement('option');opt.value=norm(p.name);opt.textContent=p.name;$('platform').append(opt)}
 render();
}
start().catch(e=>{$('notice').hidden=false;$('notice').textContent='Não foi possível carregar os dados. Tente novamente mais tarde.';$('results-count').textContent='Falha ao carregar';console.error(e)});
if('serviceWorker' in navigator&&location.protocol!=='file:')navigator.serviceWorker.register('sw.js').catch(()=>{});
