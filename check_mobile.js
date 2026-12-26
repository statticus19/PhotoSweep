const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict')
const source=fs.readFileSync('v3/index.html','utf8')
const calls=[],events={},origin='https://nas.example:5001'
let timer
const listeners={addEventListener:(k,f)=>events[k]=f,removeEventListener:k=>delete events[k]}
const env=vm.createContext({URL,URLSearchParams,window:{...listeners,open:u=>calls.push(u)},document:{...listeners,hidden:false},location:{origin,assign:u=>calls.push(u)},setTimeout:f=>timer=f,clearTimeout:()=>timer=null})
vm.runInContext(source.slice(source.indexOf('function driveOS'),source.indexOf('function driveButton')),env)
const id='123456789012345678',path='/d/f/'+id,web=origin+path
const html='function getDriveLink(){return "'+id+'";} window.getDriveDSID = function(){ return "nas-123"; }; SynoToken=secret'
const link=(os,h=html)=>env.driveNativeLink(h,path,origin,os)
assert.equal(env.driveOS({userAgent:'iPhone'}),'ios')
assert.equal(env.driveOS({userAgent:'Android'}),'android')
assert.equal(env.driveOS({userAgent:'Windows'}),'desktop')
const ios=new URL(link('ios'))
assert.equal(ios.hostname,'driveupdate.synology.com')
assert.equal(ios.searchParams.get('origin_uri'),web)
assert.equal(ios.searchParams.get('permanent_link'),id)
assert.equal(ios.searchParams.get('ds_id'),'nas-123')
assert(!ios.href.includes('secret'))
const android=link('android')
assert(android.startsWith('intent://open/#Intent;scheme=synodrive;package=com.synology.dsdrive;'))
assert(android.includes(';B.https=true;'))
assert(android.includes('S.browser_fallback_url='+encodeURIComponent(web)))
assert.equal(link('ios',''),'')
assert.equal(link('ios',html.replace(id,'wrong')),'')
env.launchDrive(path,'desktop','')
assert.equal(calls.pop(),web)
env.launchDrive(path,'android',android)
assert.equal(calls.pop(),android)
timer()
assert.equal(calls.pop(),web)
console.log('Drive handoff tests passed')

async function testTimeline(){
 const data=[[{id:12,name:'/Family'}],[{id:33,parent:12,name:'/Family/Trip'}],
 [{id:1,folder_id:55,filename:'one.jpg'},{id:4242,folder_id:33,filename:'one.jpg',filesize:23}]]
 env.requestDSM=async(path,{body})=>{
  assert.equal(path,'/webapi/entry.cgi')
  assert.equal(body.get('method'),'list')
  if(body.get('api').endsWith('.Item'))assert.equal(body.get('folder_id'),'33')
  return {ok:true,json:async()=>({success:true,data:{list:data.shift()}})}
 }
 vm.runInContext(source.slice(source.indexOf('async function timelinePath'),source.indexOf('function photosLink')),env)
 const item={path:'Photos/Family/Trip/one.jpg',name:'one.jpg',size:23}
 assert.equal(await env.timelinePath(item),'/?launchApp=SYNO.Foto.AppInstance#/personal_space/timeline/item/4242')
 await assert.rejects(env.timelinePath({...item,path:'Drive/one.jpg'}),/Outside/)
 data.push([])
 await assert.rejects(env.timelinePath(item),/No exact/)
 console.log('Timeline tests passed')
}
testTimeline().catch(e=>{console.error(e);process.exitCode=1})
