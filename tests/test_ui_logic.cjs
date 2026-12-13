const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
const root=path.join(__dirname,'..','site');
const values={search:{value:''},region:{value:'all'},period:{value:'all'},certainty:{value:'all'},platform:{value:'all'}};
const context=vm.createContext({console,document:{getElementById:id=>values[id]},localStorage:{getItem:()=>null,setItem:()=>{}},Intl,Date,URL});
const source=fs.readFileSync(path.join(root,'app.js'),'utf8').split("$('results').addEventListener")[0];
vm.runInContext(source,context);
context.raw={items:[{id:'a',kind:'series',title:'Example series',seasons:[{number:1,total:1,episodes:[{number:1,date:'2027-02-01',kind:'streaming',region:'GLOBAL',status:'prevista'}]}]}]};
context.ann={items:[{id:'b',kind:'movie',title:'Duna',seasons:[],releases:[{kind:'cinema',date:'2027-03-01',region:'BR',status:'prevista'}]}]};
assert(vm.runInContext("mergeFeeds([raw,ann]).length === 2",context));
assert(vm.runInContext("searchMatch(ann.items[0], 'Dunna')",context));
assert(vm.runInContext("dateLabel('2027-03-01','month').includes('aprox.')",context));
assert.equal(vm.runInContext("dateLabel(null)",context),'Por definir');
assert.equal(vm.runInContext("timeLabel(null)",context),'Por definir');
assert(vm.runInContext("regionText('GLOBAL').includes('não confirmado')",context));
assert(vm.runInContext("allEvents(mergeFeeds([raw])[0]).length>0",context));
assert(vm.runInContext("card({item:mergeFeeds([ann])[0],events:allEvents(mergeFeeds([ann])[0])}).includes('Duna')",context));
assert.equal(vm.runInContext("safe('javascript:alert(1)')",context),'');
assert(vm.runInContext("mergeFeeds([{items:[{id:'a',title:'Show',kind:'series',imdb:'tt1'}]},{items:[{id:'b',title:'Série',kind:'series',imdb:'tt1',source:'TMDB'}]}]).length===1",context));
// Regressão: uma estreia antiga não pode ser exibida como lançamento previsto,
// inclusive se o JSON em cache ainda tiver a data antiga e placeholders.
vm.runInContext(`
 const legacy={id:'classic',kind:'movie',title:'Clássico',source:'TMDB',seasons:[],releases:[
   {kind:'cinema',date:'1977-11-17',region:'BR',status:'prevista',source:'TMDB'},
   {kind:'streaming',date:null,region:'BR',status:'por_definir',source:'TMDB'}]};
 const revived={...legacy,id:'relancamento',title:'Relançamento',releases:[...legacy.releases,
   {kind:'cinema',date:plus(8),region:'BR',status:'prevista',source:'TMDB'},
   {kind:'cinema',date:plus(-5),region:'BR',status:'prevista',source:'TMDB'}]};
 const [oldMovie,newMovie]=mergeFeeds([{items:[legacy,revived]}]);
 items=[oldMovie,newMovie];
`,context);
assert.equal(vm.runInContext("isRadarItem(oldMovie)",context),false);
assert.equal(vm.runInContext("isRadarItem(newMovie)",context),true);
assert.equal(vm.runInContext("filtered().length",context),1);
assert.equal(vm.runInContext("filtered()[0].events[0].date===plus(8)",context),true);
assert.equal(vm.runInContext("filtered()[0].events.some(e=>e.date==='1977-11-17')",context),false);
values.period.value='upcoming';
assert.equal(vm.runInContext("filtered()[0].events.length",context),1);
values.period.value='recent';
assert.equal(vm.runInContext("filtered()[0].events[0].date===plus(-5)",context),true);
values.period.value='unknown';
assert.equal(vm.runInContext("filtered().length",context),1);
values.period.value='all';
assert.equal(vm.runInContext("inRadar({date:plus(-31)})",context),false);
assert.equal(vm.runInContext("inRadar({date:plus(-30)})",context),true);
assert.equal(vm.runInContext("isRadarItem({...oldMovie,tracked:true})",context),true);
// Regressão: filmes e séries misturados devem seguir a data de lançamento,
// com prioridade brasileira apenas no mesmo dia, salvo modo Brasil primeiro.
vm.runInContext(`
 const opening=(id,title,kind,days,region)=>({id,title,kind,seasons:[],releases:[
   {kind:kind==='movie'?'cinema':'streaming',date:plus(days),region,status:'prevista',source:'Exemplo'}]});
 const mixed=mergeFeeds([{items:[
   opening('br2','Filme BR','movie',2,'BR'),
   opening('int0','Série global','series',0,'GLOBAL'),
   opening('br0','Série BR','series',0,'BR'),
   opening('int1','Filme internacional','movie',1,'US'),
   opening('br4','Série BR futura','series',4,'BR'),
   {...opening('both','Série com datas distintas','series',6,'BR'),releases:[
     {kind:'streaming',date:plus(6),region:'BR',status:'prevista',source:'Exemplo'},
     {kind:'streaming',date:plus(3),region:'GLOBAL',status:'prevista',source:'Exemplo'}]}
 ]}]);
 items=mixed;
`,context);
values.period.value='upcoming';
values.region.value='all';
const ids=()=>vm.runInContext("filtered().map(x=>x.item.id).join(',')",context);
assert.equal(ids(),'br0,int0,int1,br2,both,br4');
assert.equal(vm.runInContext("filtered().find(x=>x.item.id==='both').events[0].region",context),'GLOBAL');
assert.equal(vm.runInContext("filtered().length",context),6);
values.region.value='br_first';
assert.equal(ids(),'br0,br2,br4,both,int0,int1');
assert.equal(vm.runInContext("filtered().find(x=>x.item.id==='both').events[0].region",context),'BR');
assert.equal(vm.runInContext("filtered().length",context),6);
values.region.value='BR';
assert.equal(ids(),'br0,br2,br4,both');
values.region.value='INT';
assert.equal(ids(),'int0,int1,both');
values.region.value='all';
vm.runInContext("tab='movie'",context);
assert.equal(ids(),'int1,br2');
vm.runInContext("tab='series'",context);
assert.equal(ids(),'br0,int0,both,br4');
vm.runInContext("tab='all'",context);
assert.equal(ids(),'br0,int0,int1,br2,both,br4');
// Regressão: mesmo se a ficha de maior conteúdo vier em inglês, manter
// o nome brasileiro verificado e pesquisar pelos nomes alternativos.
vm.runInContext(`
 const english={id:'tvmaze:77414',kind:'series',title:'City of God: The Fight Rages On',original_title:'City of God: The Fight Rages On',imdb:'tt27535062',source:'TVmaze',seasons:[],releases:[{kind:'streaming',date:plus(1),region:'GLOBAL',status:'prevista'}]};
 const localized={id:'wiki:example',kind:'series',title:'Cidade de Deus: A Luta Não Para',original_title:'Cidade de Deus: A Luta Não Para',original_title_verified:true,imdb:'tt27535062',source:'Wikidata',title_priority:100,title_source:'TMDB',title_source_url:'https://www.themoviedb.org/tv/100',title_aliases:['City of God: The Fight Rages On','Cidade de Deus: A Luta Não Para']};
 const englishTmdb={id:'tmdb:tv:100',kind:'series',title:'City of God: The Fight Rages On',source:'TMDB',imdb:'tt27535062',title_priority:50,tmdb_id:100};
 const localizedJoined=mergeFeeds([{items:[english,localized,englishTmdb]}]);
`,context);
assert.equal(vm.runInContext("localizedJoined.length",context),1);
assert.equal(vm.runInContext("localizedJoined[0].title",context),'Cidade de Deus: A Luta Não Para');
assert.equal(vm.runInContext("searchMatch(localizedJoined[0],'City of God')",context),true);
assert.equal(vm.runInContext("searchMatch(localizedJoined[0],'Cidade de Deus')",context),true);
assert.equal(vm.runInContext("localizedJoined[0].releases.length",context),1);
assert.equal(vm.runInContext("localizedJoined[0].sources.some(s=>s.name==='TMDB'&&s.url==='https://www.themoviedb.org/tv/100')",context),true);
console.log('Testes da lógica do site: OK');
