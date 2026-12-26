const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
function el(){return {style:{},children:[],click(){this.onclick()},querySelector(){return this.media},prepend(m){this.media=m;m.isConnected=true},remove(){this.isConnected=false},append(...xs){this.children.push(...xs)},replaceChildren(){this.children=[]},showModal(){this.open=true},close(){this.open=false}}}
const nodes={}, document={createElement:el,getElementById:id=>nodes[id]??=el()};
vm.runInNewContext(fs.readFileSync('PhotoSweep.html','utf8').split('<script>')[1].split('</script>')[0],{document,URL});
const n=nodes;
n.stage.media.onload();n.keep.click();n.stage.media.onload();
n.stage.onpointerdown({isPrimary:false,target:{}});
document.onkeydown({preventDefault(){},key:'ArrowLeft',target:{matches:()=>false}});
assert.equal(n.trash.textContent,'Queue · 1');n.trash.click();
n.list.children[0].children[2].click();assert.equal(n.name.textContent,'Blue hour');
n.skip.click();n.undo.click();assert.equal(n.name.textContent,'Blue hour');
n.stage.media.onload();n.stage.setPointerCapture=()=>{};
n.stage.onpointerdown({isPrimary:true,clientX:230,clientY:100,target:{}});
n.stage.onpointerup({clientX:20,clientY:112});assert.equal(n.trash.textContent,'Queue · 1');
n.undo.click();assert.equal(n.trash.textContent,'Queue · 0');
let video=new Blob(['fixture']);video.name='test.mov';
n.files.onchange({target:{files:[video]}});assert(n.stage.media.muted);n.stage.media.onloadeddata();n.keep.click();assert.equal(n.name.textContent,'Review complete');
console.log('Review logic passed')
const ui={};
const dom={createElement:el,getElementById:id=>ui[id]??=el()};
dom.getElementById('source').replaceChildren=(...children)=>{
 ui.source.children=children;ui.demo=null
};
let mock={ok:true,status:200,json:async()=>({photosweep:"PHOTOS_MISSING"})};
vm.runInNewContext(fs.readFileSync('PhotoSweep.html','utf8').split('<script>')[1].split('</script>')[0],{
 document:dom, URL, location:{pathname:'/webman/3rdparty/PhotoSweep/index.html'},
 fetch:async(path,opts)=>{if(path==='/webman/login.cgi')return {ok:true,json:async()=>({SynoToken:'fixture'})};if(path.includes('action=list')){assert.equal(opts.headers['X-SYNO-TOKEN'],'fixture');assert.equal(opts.mode,'same-origin');assert.equal(opts.redirect,'error')}return mock}
});
assert(ui.panel.open);
assert.deepEqual(ui.source.children,[ui.nas]);
(async()=>{
 await ui.nas.onclick();
 assert.match(ui.summary.textContent,/PHOTOS_MISSING/);
 mock={ok:false,status:403,json:async()=>{throw Error('HTML error page')}};
 await ui.nas.onclick();
 assert.match(ui.summary.textContent,/probe HTTP 403/);
 console.log('DSM dialog passed');
})();
async function stationTest(){
 const fields={},doc={createElement:el,getElementById:k=>fields[k]??=el()};
 let written;
 const fetch=async(path,opts)=>{
  const u=new URL(path,'https://test.invalid/'), q=u.searchParams;
  let body;
  if(path==='/webman/login.cgi')body={SynoToken:'fixture'};
  else if(q.get('action')==='list')body={photosweep:'HOME_OWNER'};
  else if(q.get('action')==='marks'){
   if(opts.method==='POST'){written=JSON.parse(opts.body);return {status:204}}
   body={marks:{}}
  }else{
   const dir=JSON.parse(q.get('folder_path'));
   assert.equal(opts.headers['X-SYNO-TOKEN'],'fixture');
   const files=dir==='/home/Photos'?
    [{name:'mobile',path:dir+'/mobile',isdir:true},{name:'outside.jpg',path:'/homes/bob/outside.jpg'}]:
    [{name:'cat #1.jpg',path:dir+'/cat #1.jpg',additional:{size:120}}];
   body={success:true,data:{files,total:files.length}}
  }
  return {ok:true,json:async()=>body}
 };
 vm.runInNewContext(fs.readFileSync('PhotoSweep.html','utf8').split('<script>')[1].split('</script>')[0],{
  document:doc, URL,URLSearchParams,TextEncoder,crypto:require('node:crypto').webcrypto,fetch,location:{pathname:'/webman/3rdparty/PhotoSweep/index.html'}
 });
 await fields.nas.onclick();
 assert.equal(fields.name.textContent,'cat #1.jpg');
 assert.match(fields.count.textContent,/0 \/ 1/);
 assert(!fields.stage.media.src.includes('fixture'));
 fields.stage.media.onload();fields.keep.click();
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(written.mark.keep,true);assert.equal(written.path,undefined);
 assert.match(written.id,/^[a-f0-9]{64}$/);
 console.log('File Station fallback passed')
}
stationTest();
