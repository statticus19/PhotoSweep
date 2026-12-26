const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict')
const root=process.argv[2]||'ui'
const source=fs.readFileSync(root+'/index.html','utf8')
const context=vm.createContext({fetch:async path=>({ok:true,json:async()=>JSON.parse(fs.readFileSync(root+'/'+path,'utf8'))})})
vm.runInContext(source.slice(source.indexOf('const placeTiles='),source.indexOf('function downloadURL')),context)
async function verify(){
 for(const [lat,lon,label] of [
 // Public landmarks, including two points within Seattle.
 [47.6205,-122.3493,'Seattle, Washington'],
 [47.6097,-122.3425,'Seattle, Washington'],
 [37.8024,-122.4058,'San Francisco, California'],
 [41.8827,-87.6233,'Chicago, Illinois'],
 [42.36,-71.056,'Boston, Massachusetts'],
 [39.7392,-104.9849,'Denver, Colorado'],
 [30.2747,-97.7404,'Austin, Texas'],
 [40.7484,-73.9857,'New York, New York']]){
  const result=await context.censusPlace(lat+', '+lon)
  console.log(result)
  assert.equal(result,label)
 }
}
verify()
