import {readFileSync as read, writeFileSync as write, mkdirSync} from 'node:fs'
import {gzipSync} from 'node:zlib'
import {createHash} from 'node:crypto'
import {fileURLToPath} from 'node:url'

process.chdir(fileURLToPath(new URL('.',import.meta.url)))
mkdirSync('docs',{recursive:true})
const digest=data=>createHash('sha256').update(data).digest()
const item=data=>({hash:digest(data).toString('hex'),data:data.toString('base64')})
const names=['boot.py','settings.py','loader.py','deal_button.py','dealer.py','profiles.py','control.py','board.py','web.py','main.py','ota.py','index.html','build.txt']
const base={}, variants={}
const current=read('firmware/build.txt','utf8').trim()
if(!/^\d{6}$/.test(current)||!Number(current))throw Error('Expected six-digit build')
const builds=[current,...['020179','020178','020177','020176','020175','020174','020173','020172','020171','020170','020169','020168','020167','020166','020165','020164','020163','020162','020161','020160','020159','020154','020150','020142','020136','020135','020132','020131','020130'].filter(v=>v!==current)]
const filename=(ver,build)=> (Number(build)<20154?'Orbit128-':'OrbitLite-')+ver+'.dealer'
function archived(ver,build){
 const pkg=read('docs/'+filename(ver,build))
 const body=pkg.subarray(0,-32)
 if(body.toString('ascii',0,8)!=='ORBIT128'||!digest(body).equals(pkg.subarray(-32)))throw Error('Invalid '+ver)
 let offset=8+4*(names.length-3)
 const files=names.slice(3).map((_,i)=>{
  const n=body.readUInt32BE(8+i*4)
  const part=body.subarray(offset,offset+n)
  offset+=n
  if(!n||part.length!==n)throw Error('Invalid length in '+ver)
  return part
 })
 if(offset!==body.length||files.at(-1).toString()!==build)throw Error('Version mismatch in '+ver)
 return files
}
const options=[]
for(const build of builds){
 const ver='v'+[0,2,4].map(i=>Number(build.slice(i,i+2))).join('.')
 options.push('<option data-package="'+filename(ver,build)+'">'+ver+'</option>')
 const archive=build===current?null:archived(ver,build)
 const contents=names.map((name,i)=>{
  if(archive&&i>=3)return archive[i-3]
  if(name==='build.txt')return Buffer.from(build)
  const data=read('firmware/'+name)
  if(name==='index.html')return gzipSync(data,{level:9})
  if(i<3||!name.endsWith('.py'))return data
  // Match pack_update.payload for both USB and OTA.
  return Buffer.from(data.toString().replace(/^[ \t]*(?:#[^\n]*)?\r?\n/gm,'')
   .replace(/^ +/gm,spaces=>spaces.slice(Math.floor(spaces.length*3/4))))
 })
 variants[ver]={}
 for(const [i,name] of names.entries()){
  const f=item(contents[i])
  if(build===current)base[name]=f
  else if(base[name].hash!==f.hash)variants[ver][name]=f
 }
 if(archive)continue
 const parts=contents.slice(3)
 const header=Buffer.alloc(8+4*parts.length)
 header.write('ORBIT128')
 parts.forEach((part,i)=>header.writeUInt32BE(part.length,8+i*4))
 const body=Buffer.concat([header,...parts])
 if(!parts.every(p=>p.length)||body.length+32>150000||body.length+32<=1024)throw Error('Invalid OTA size')
 write('docs/'+filename(ver,build),Buffer.concat([body,digest(body)]))
}
// Keep the device page standalone, including when packaged by pack_update.py.
const locale=read('firmware/index.html','utf8').match(/\/\/ BEGIN shared locale([\s\S]+?)\/\/ END shared locale/)
if(!locale)throw Error('Missing browser language helper')
const js=locale[1]+read('src/serial.js','utf8')+'\n'+read('src/installer.js','utf8')
 .replace('BUNDLE_DATA',()=>JSON.stringify(base)).replace('VARIANTS_DATA',()=>JSON.stringify(variants))
const html=read('src/page.html','utf8').replace('IMAGE_DATA',()=>read('src/orbit.png').toString('base64'))
 .replace('VERSION_OPTIONS',options.join('')).replace('OTA_PATH',filename(Object.keys(variants)[0],current))
 .replace('INSTALL_SCRIPT',()=>js)
write('docs/index.html',html)
console.log('Orbit Lite',Object.keys(variants),Buffer.byteLength(html),'bytes')
