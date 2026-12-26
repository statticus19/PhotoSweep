const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs')
function el(){return {hidden:true,dataset:{},classList:{contains:()=>false},append(){},add(){},replaceChildren(){},querySelector(){},close(){},showModal(){this.open=true},setPointerCapture(){}}}
const nodes={},document={getElementById:k=>nodes[k]??=el(),createElement:el,body:el()}
let posts=[]
const rows=Array.from({length:31},(_,i)=>({name:i+'.jpg',id:String(i),path:'Photos/'+i+'.jpg',size:20}))
async function fetch(url,opts){
 const data=url.includes('v3=start')?{rules:{Photos:true},prefs:{}}:url.includes('v3=page')?{rows:rows.slice(),counts:[31,0,0,0],status:'ready'}:{}
 if(url.includes('v3=review'))posts.push(JSON.parse(opts.body))
 if(url.includes('v3=schedule')){posts.push(JSON.parse(opts.body));Object.assign(data,{due:123,ticket:'fixture'})}
 if(url.includes('v3=cancel'))posts.push({mark:null})
 return {ok:true,json:async()=>data,blob:async()=>new Blob(['abc'],{type:'image/jpeg'})}
}
const ctx=vm.createContext({document,fetch,Option:el,Image:class{async decode(){}},URL,URLSearchParams,clearTimeout,setTimeout,AbortController,window:{}})
const run=s=>vm.runInContext(s,ctx)
run(fs.readFileSync('v3/index.html','utf8').split('<script>')[1].split('</script>')[0])
setImmediate(async()=>{
 assert.equal(run('deck[0].name'),'0.jpg')
 assert.equal(run('cache.size'),6)
 await nodes.keep.onclick()
 assert.equal(run('deck[0].name'),'1.jpg')
 await nodes.reject.onclick()
 assert.equal(nodes.trash.textContent,'Queue · 1')
 await nodes.undo.onclick()
 assert.equal(run('deck[0].name'),'1.jpg')
 assert.equal(posts[2].mark,null)
 assert.equal(run("selected({'Drive':true,'Drive/A':false},'Drive/A/file')"),false)
 console.log('DSM interface simulation passed')
})
async function loginTest(){
 const els={},events={addEventListener(){},removeEventListener(){}}
 let active=false,frame,removed=false
 const doc={...document,...events,getElementById:k=>els[k]??=el(),createElement:k=>k==='iframe'?frame={remove(){removed=true}}:el()}
 const env=vm.createContext({document:doc,window:events,Option:el,Image:class{async decode(){}},URL,URLSearchParams,clearTimeout,setTimeout,AbortController,
 fetch:async(url,opts)=>!active&&url.includes('v3=start')?{ok:true,status:200,json:async()=>({photosweep:'COOKIE_MISSING'})}:fetch(url,opts)})
 vm.runInContext(fs.readFileSync('v3/index.html','utf8').split('<script>')[1].split('</script>')[0],env)
 await new Promise(setImmediate)
 assert.equal(frame.src,'/')
 assert.equal(els.login.hidden,false)
 els.login.querySelector=()=>frame
 active=true
 await vm.runInContext('init()',env)
 await new Promise(setImmediate)
 assert.ok(removed&&els.login.hidden)
 assert.equal(vm.runInContext('deck[0].name',env),'0.jpg')
 console.log('Signed-out to authenticated library simulation passed')
}
loginTest()
setImmediate(async()=>{
 const video={isConnected:true,setAttribute(){},load(){},play(){return Promise.reject(Error('autoplay blocked'))}}
 const play=el()
 document.createElement=t=>t==='video'?video:play
 run("deck=[{id:'clip',name:'clip.mov',path:'Photos/clip.mov',video:true,size:3}];render()")
 await Promise.resolve()
 assert.equal(play.hidden,false)
 assert.ok(video.playsInline&&video.muted)
 await video.onerror()
 assert.ok(video.src.startsWith('blob:'))
 console.log('Manual play and typed video fallback simulation passed')
})
async function queueTest(){
 const crypto=require('node:crypto')
 const item={name:'test.jpg',path:'Photos/test.jpg',size:3,mark:{ticket:'token'}}
 const path='/home/'+item.path
 let portable=crypto.createHash('sha256').update(JSON.stringify([path,3,77])).digest('hex')
 let deletes=0,completed=0
 async function fake(url,opts){
  let data={}
  if(url.includes('v3=eligible'))data={portable}
  else if(url.includes('v3=completed'))completed++
  else{
   assert.equal(opts.method,'POST')
   assert.equal(opts.body.get('path'),JSON.stringify([path]))
   if(opts.body.get('method')==='delete'){
    assert.equal(opts.body.get('recursive'),'false')
    deletes++;data={success:true}
   }else data={success:true,data:{files:[{name:item.name,path,isdir:false,additional:{size:3,time:{mtime:77}}}]}}
  }
  return {ok:true,json:async()=>data}
 }
 const env=vm.createContext({document:{...document,getElementById:()=>el()},window:{confirm:()=>false},item,crypto:crypto.webcrypto,TextEncoder,URLSearchParams,fetch:fake})
 const src=fs.readFileSync('v3/index.html','utf8').split('<script>')[1].split('</script>')[0]
 const invoke=s=>vm.runInContext(s,env)
 invoke(src.slice(0,src.lastIndexOf('init()'))+"rules={Photos:true}")
 assert.equal(deletes,0)
 await invoke("opened=true;status='ready';item.mark.due=1;page=async()=>({rows:[item],counts:[1,1,1]});load=()=>{};automaticCleanup()")
 assert.equal(deletes,1);assert.equal(completed,1)
 portable='changed'
 await assert.rejects(invoke('deleteOne(item)'))
 assert.equal(deletes,1)
 console.log('Simulated automatic File Station deletion and changed-file tests passed')
}
queueTest()
async function infoTest(){
 const els={},doc={...document,createElement:()=>({...el(),setAttribute(){}}),getElementById:id=>els[id]??=el()}
 doc.getElementById('infoView').children=[];els.infoView.append=function(x){this.children.push(x)}
 const env=vm.createContext({window:{},document:doc,URL,URLSearchParams,AbortController})
 const src=fs.readFileSync('v3/index.html','utf8').split('<script>')[1].split('</script>')[0]
 const invoke=s=>vm.runInContext(s,env)
 invoke(src.slice(0,src.lastIndexOf('init()')))
 const tiff=Buffer.alloc(120)
 tiff.write('II');tiff.writeUInt16LE(42,2);tiff.writeUInt32LE(8,4)
 tiff.writeUInt16LE(2,8)
 function tag(pos,key,type,len,value){
  tiff.writeUInt16LE(key,pos);tiff.writeUInt16LE(type,pos+2)
  tiff.writeUInt32LE(len,pos+4);tiff.writeUInt32LE(value,pos+8)
 }
 tag(10,272,2,10,72);tag(22,34665,4,1,40)
 tiff.writeUInt16LE(1,40);tag(42,36867,2,20,90)
 tiff.write('iPhone 16',72);tiff.write('2026:12:24 08:15:30',90)
 env.data=tiff.buffer
 assert.equal(invoke('inspectPhoto(data).Camera'),'iPhone 16')
 assert.equal(invoke("inspectPhoto(data)['Date taken']"),'2026-12-24 08:15:30')
 await invoke("showInfo({video:true,station:true,path:'Photos/IMG 0001.MOV',name:'IMG 0001.MOV',size:12})")
 assert.equal(els.infoView.children[0].value,"IMG 0001.MOV")
 assert.equal(els.infoView.children[1].textContent,"Download original")
 assert(!els.infoView.children.some(x=>/^Copy /.test(x.textContent)))
 console.log("Metadata and Info controls passed")
}
infoTest()
for(const le of [true,false]){
 const data=new ArrayBuffer(180),d=new DataView(data)
 const short=(i,v)=>d.setUint16(i,v,le),long=(i,v)=>d.setUint32(i,v,le)
 short(0,le?0x4949:0x4d4d);short(2,42);long(4,8);short(8,1)
 short(10,34853);short(12,4);long(14,1);long(18,26);short(26,6)
 function tag(k,t,n,v){
  const p=28+12*(k-1)
  short(p,k);short(p+2,t);long(p+4,n)
  if(t===5)long(p+8,v);else d.setUint8(p+8,v)
 }
 tag(1,2,2,83);tag(2,5,3,108);tag(3,2,2,87);tag(4,5,3,132)
 tag(5,1,1,1);tag(6,5,1,156)
 ;[12,30,0,45,15,0,20].forEach((v,i)=>{long(108+i*8,v);long(112+i*8,1)})
 ctx.gpsData=data
 assert.equal(run('inspectPhoto(gpsData).Location'),'-12.500000, -45.250000')
 assert.equal(run('inspectPhoto(gpsData).Altitude'),'-20 m')
 tag(1,2,2,78);tag(3,2,2,69)
 assert.equal(run('inspectPhoto(gpsData).Location'),'12.500000, 45.250000')
 long(112,0)
 assert.equal(run('inspectPhoto(gpsData).Location'),undefined)
}
console.log('GPS tests passed')
assert.equal(run("nearestCity([[10.002,-20.003,'Sample City'],[15,-25,'Other']], '10.001, -20.002')"),'Sample City')
assert.equal(run("nearestCity([[10,-20,'Far']], '0, 0')"),'No nearby city listed')
console.log('Nearest place tests passed')
ctx.location={href:'https://example.test/webman/3rdparty/PhotoSweep/index.html'}
assert.ok(run("downloadURL({path:'Photos/a.mov',id:'test'})").endsWith('&download=1'))
assert.equal(new URL(run("downloadURL({station:true,url:'/webapi/entry.cgi?mode=open'})"),ctx.location.href).searchParams.get('mode'),'"download"')
console.log('Download route tests passed')
assert.equal(run("googleMapsURL('10.100000, -20.500000')"),'https://www.google.com/maps/search/?api=1&query=10.100000%2C-20.500000')
async function captionTest(){
 const caption=el(),localDoc={...document,getElementById:id=>id==='name'?caption:el()}
 const env=vm.createContext({document:localDoc,window:{},setTimeout,clearTimeout,AbortController,URLSearchParams})
 const src=fs.readFileSync('v3/index.html','utf8').split('<script>')[1].split('</script>')[0]
 const call=s=>vm.runInContext(s,env)
 call(src.slice(0,src.lastIndexOf('init()')))
 assert.equal(call('stage.onpointerdown'),undefined)
 assert.equal(call('stage.onpointerup'),undefined)
 call("document.onkeydown({key:'ArrowLeft',target:{}})")
 assert.equal(call('historyStack.length'),0)
 const url=call("folderURL({path:'Photos/Family & Friends/Trip #1/IMG_001.jpg'})")
 const param=new URL(url,'https://example.test').searchParams.get('launchParam')
 assert.equal(decodeURIComponent(param),'openfile=/home/Photos/Family & Friends/Trip #1/')
 call("cities=[[10,-20,'Example, Region']];showCaption({details:{fields:{Location:'10, -20'}}})")
 await new Promise(resolve=>setTimeout(resolve,350))
 assert.equal(caption.textContent,'Example, Region')
 call("showCaption({details:{fields:{}}})")
 assert.equal(caption.textContent,'')
 call('showCaption(null)')
 console.log('Location, blank caption, button-only review and personal folder URL passed')
}
captionTest()
async function driveTest(){
 let response='{"success":true,"data":{"type":"folder","file_id":123456789123456789,"name":"Family & Friends"}}'
 const env=vm.createContext({document:{...document,getElementById:()=>el()},window:{},URLSearchParams,fetch:async(path,opts)=>{
  if(opts.method==='HEAD')return {status:200}
  assert.equal(opts.body.get('method'),'get')
  assert.equal(opts.body.get('api'),'SYNO.SynologyDrive.Files')
  assert.equal(JSON.parse(opts.body.get('path')),'/mydrive/Photos/Family & Friends')
  return {ok:true,text:async()=>response}
 }})
 const src=fs.readFileSync('v3/index.html','utf8').split('<script>')[1].split('</script>')[0]
 vm.runInContext(src.slice(0,src.lastIndexOf('init()')),env)
 const open=()=>vm.runInContext("driveFolder({path:'Photos/Family & Friends/IMG_1.jpg'})",env)
 assert.equal(await open(),'/d/f/123456789123456789')
 response='{"success":true,"data":{"permanent_link":"https://other.example/drive/d/f/xyz"}}'
 assert.equal(await open(),'/drive/d/f/xyz')
 response='{"success":false,"error":{"code":1003}}'
 await assert.rejects(open(),/1003/)
 console.log('Drive path, large ID, same-origin link and unavailable folder tests passed')
}
driveTest()

const osm=new URL(run("osmURL('10.100000, -20.500000')"))
assert.equal(osm.origin,'https://www.openstreetmap.org')
assert.equal(osm.searchParams.get('marker'),'10.1,-20.5')
const [west,south,east,north]=osm.searchParams.get('bbox').split(',').map(Number)
assert(west < -20.5 && east > -20.5 && south < 10.1 && north > 10.1)
assert.equal(run("osmURL('')"),'')
assert.equal(run("osmURL('90, 0')"),'')
assert.equal(run("osmURL('0, 181')"),'')
assert(run("osmURL('-12.5, 0')").endsWith('marker=-12.5,0'))
console.log('OpenStreetMap bounds and markers passed')
