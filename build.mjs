import {readFileSync as read, writeFileSync as write, mkdirSync} from 'node:fs'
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
const builds=current==='020131'?[current,'020130']:[current]
const options=[]
for(const build of builds){
 const ver='v'+[0,2,4].map(i=>Number(build.slice(i,i+2))).join('.')
 options.push('<option>'+ver+'</option>')
 const contents=names.map(name=>{
  if(name==='build.txt')return Buffer.from(build)
  const buf=read('firmware/'+name)
  if(name==='index.html'&&build!==current)return Buffer.from(buf.toString().replace('固件包 · 支持重刷与降级','固件包'))
  return buf
 })
 variants[ver]={}
 for(const [i,name] of names.entries()){
  const f=item(contents[i])
  if(build===current)base[name]=f
  else if(base[name].hash!==f.hash)variants[ver][name]=f
 }
 const parts=contents.slice(3)
 const header=Buffer.alloc(8+4*parts.length)
 header.write('ORBIT128')
 parts.forEach((part,i)=>header.writeUInt32BE(part.length,8+i*4))
 const body=Buffer.concat([header,...parts])
 if(!parts.every(p=>p.length)||body.length+32>150000||body.length+32<=1024)throw Error('Invalid OTA size')
 write('docs/Orbit128-'+ver+'.dealer',Buffer.concat([body,digest(body)]))
}
const js=read('src/serial.js','utf8')+'\n'+read('src/installer.js','utf8')
 .replace('BUNDLE_DATA',()=>JSON.stringify(base)).replace('VARIANTS_DATA',()=>JSON.stringify(variants))
const html=read('src/page.html','utf8').replace('IMAGE_DATA',()=>read('src/orbit.png').toString('base64'))
 .replace('VERSION_OPTIONS',options.join('')).replace('OTA_PATH','Orbit128-'+Object.keys(variants)[0]+'.dealer')
 .replace('INSTALL_SCRIPT',()=>js)
write('docs/index.html',html)
console.log('Orbit 128',Object.keys(variants),Buffer.byteLength(html),'bytes')
