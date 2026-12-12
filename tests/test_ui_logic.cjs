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
console.log('Testes da lógica do site: OK');
