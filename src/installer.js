const $=name=>document.getElementById(name)
const base=BUNDLE_DATA
const variants=VARIANTS_DATA
let bundle=base
function selectBuild(){
 const k=$('version').value
 $('download').href='Orbit128-'+k+'.dealer'
 $('download').title='下载 '+k+' 固件包'
 bundle={...base,...variants[k]}
}
$('version').onchange=selectBuild
selectBuild()
const original='09cea0bc2e2b1aafc5f5b77561a6bbc6e459543100250fb7454317a280595793'
const motor='f1e85d1694ff9fef758a76343ad83bc4c64f722f4874654fc4a1700e24eddb66'
const rc='6020792b2971e00d450e2c8874752afdda463eeca81b79a3aa0f6cdeeecb9918'
const marker='orbit128-web-00001'
const path='/dealer/',stage='/orbit128_tmp/'
const hex=bytes=>Array.from(bytes,x=>x.toString(16).padStart(2,'0')).join('')
const digest=async bytes=>hex(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)))
const payload=name=>Uint8Array.from(atob(bundle[name].data),c=>c.charCodeAt(0))
let device,info,busy=false
function log(msg){
 const out=$('log')
 out.textContent+='\n'+new Date().toTimeString().slice(0,8)+'   '+msg
 out.scrollTop=out.scrollHeight
}
function state(title,msg,style=''){
 $('status').textContent=title
 $('status').className='muted '+style
 $('hint').textContent=msg
 $('hint').className=style
}
function step(n){
 document.querySelectorAll('li').forEach((el,i)=>el.className=i<n?'done':i===n?'active':'')
}
function progress(name,n){
 $('track').hidden=false
 $('task').textContent=name
 $('percent').textContent=Math.floor(n)+'%'
 document.querySelector('progress').value=n
}
function buttons(text){
 $('caption').textContent=text
 $('version').disabled=busy||!!device
 $('action').disabled=busy
 $('release').hidden=!device||busy
}
const prelude=String.raw`import os,sys,machine,gc,hashlib,binascii
gc.collect()
def _check(value):
 if not value: raise ValueError('verification failed')
def _hash(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  while True:
   b=f.read(512)
   if not b: break
   h.update(b)
 return binascii.hexlify(h.digest()).decode()
def _file(p):
 try: return os.stat(p)[6]
 except OSError: return -1
def _tag(p):
 if _file(p)==18:
  with open(p) as f: return f.read(18)
 return '-'
def _copy(a,b):
 with open(a,'rb') as f, open(b,'wb') as g:
  while True:
   block=f.read(512)
   if not block: break
   _check(g.write(block)==len(block))
def _snap():
 s=os.statvfs('/')
 print(_hash('/boot.py'),_hash('/bbl/motors.py'),_hash('/app/rc_main.py'),s[0]*s[3],int('dealer' in os.listdir('/')),int('orbit128_tmp' in os.listdir('/')),_tag('/dealer/web.id'),_tag('/orbit128_tmp/web.id'))
print(sys.implementation._machine)`
const run=code=>device.run(code)
async function check(){
 const chip=await run(prelude)
 log('芯片 · '+chip)
 assert(/ESP32[\s-]*C3/i.test(chip),'需要原厂 CyberBrick RC 的 ESP32-C3 主板。')
 const [boot,drv,app,free,installed,tmp,tag,tmpTag]= (await run('_snap()')).split(' ')
 log('可用空间 '+Math.floor(+free/1024)+' KiB')
 for(const [name,hash,expected] of [['motors.py',drv,motor],['rc_main.py',app,rc]]){
  log(name+' · '+hash)
  assert(hash===expected,'原厂 '+name+' 版本不匹配，已停止。')
 }
 log('boot.py · '+boot)
 assert(boot===original||boot===bundle['boot.py'].hash,'启动文件未识别，已停止。')
 if(installed==='1'){
  assert(tag===marker||tag==='orbit128-web-20129','发现其他发牌机安装，已保护原有文件。')
  assert(await run("print(_hash('/dealer/rc_boot.bak'))")===original,'原厂备份校验失败。')
  if(boot!==original)return 'restore'
  return 'resume'
 }
 assert(boot===original,'缺少原安装目录。')
 if(tmp==='1')assert(tmpTag===marker||await run("print(len(os.listdir('/orbit128_tmp')))")==='0','发现未知临时目录，已停止。')
 assert(+free>=240*1024,'存储空间不足 240 KiB，已停止。')
 return 'install'
}
async function put(name,data,hash,offset,total){
 const dest=stage+name
 if(await run("print(_file('"+dest+"'))")===String(data.length)&&await run("print(_hash('"+dest+"'))")===hash)return
 await run("_out=open('/orbit128_tmp/part.tmp','wb')")
 for(let i=0;i<data.length;i+=512){
  const chunk=data.subarray(i,i+512)
  await run("_check(_out.write(binascii.unhexlify('"+hex(chunk)+"'))=="+chunk.length+")")
  progress('正在写入 '+name,5+85*(offset+i+chunk.length)/total)
 }
 await run("_out.close()\n_check(_hash('/orbit128_tmp/part.tmp')=='"+hash+"')\nos.rename('/orbit128_tmp/part.tmp','"+dest+"')\ngc.collect()")
 log(name+' · 校验通过')
}
async function install(){
 const files=Object.keys(bundle).filter(n=>n!=='boot.py')
 const total=files.reduce((n,k)=>n+payload(k).length,0)+payload('boot.py').length
 let offset=0
 for(const name of Object.keys(bundle))assert(await digest(payload(name))===bundle[name].hash,'本地文件校验失败 '+name)
 await run("if 'orbit128_tmp' not in os.listdir('/'): os.mkdir('/orbit128_tmp')\nwith open('/orbit128_tmp/web.id','w') as f: f.write('"+marker+"')\nif 'a' not in os.listdir('/orbit128_tmp'): os.mkdir('/orbit128_tmp/a')")
 await run("_copy('/boot.py','/orbit128_tmp/rc_boot.bak')\n_check(_hash('/orbit128_tmp/rc_boot.bak')=='"+original+"')")
 log('原厂启动文件已备份')
 for(const name of files){
  const data=payload(name)
  await put(['loader.py','settings.py'].includes(name)?name:'a/'+name,data,bundle[name].hash,offset,total)
  offset+=data.length
 }
 await put('web_boot.py',payload('boot.py'),bundle['boot.py'].hash,offset,total)
 progress('校验安装目录',92)
 await run("_check('dealer' not in os.listdir('/'))\n_check(_hash('/boot.py')=='"+original+"')\nos.rename('/orbit128_tmp','/dealer')")
}
async function activate(restore){
 const hash=restore?original:bundle['boot.py'].hash
 if(!restore&&info==='install'){
  for(const [name,item] of Object.entries(bundle)){
   const rel=name==='boot.py'?'web_boot.py':['settings.py','loader.py'].includes(name)?name:'a/'+name
   await run("_check(_hash('/dealer/"+rel+"')=='"+item.hash+"')")
  }
  await run("_check(_file('/dealer/next')<0)\n_check(_file('/dealer/slot')<0)")
 }
 if(!restore&&info==='resume'){
  const slot=await run("print(open('/dealer/slot').read().strip() if _file('/dealer/slot')>0 else 'a')")
  assert(['a','b'].includes(slot),'启动槽位无效。')
  await run("_check(_file('/dealer/next')<0)\n_check(_file('/dealer/"+slot+"/main.py')>0)\n_check(_file('/dealer/loader.py')>0)")
 }
 progress('切换启动入口',97)
 const source=restore?'rc_boot.bak':'web_boot.py'
 await run("_copy('/dealer/"+source+"','/dealer/boot.tmp')\n_check(_hash('/dealer/boot.tmp')=='"+hash+"')\n_check(_hash('/boot.py')=='"+(restore?bundle['boot.py'].hash:original)+"')\nos.rename('/dealer/boot.tmp','/boot.py')\n_check(_hash('/boot.py')=='"+hash+"')")
}
async function release(){
 const d=device
 device=null
 if(d)await d.close()
}
function ask(title,detail){
 const dlg=$('confirm')
 $('title').textContent=title
 $('detail').textContent=detail
 dlg.returnValue=''
 return new Promise(resolve=>{dlg.onclose=()=>resolve(dlg.returnValue==='yes');dlg.showModal()})
}
async function action(){
 if(busy)return
 busy=true
 try{
  if(!device){
   const port=await navigator.serial.requestPort({filters:[{usbVendorId:0x303a,usbProductId:0x1001}]})
   device=new Serial(port)
   $('track').hidden=true
   $('current').textContent='检测中'
   step(0)
   buttons('正在检测')
   state('正在连接','正在检测主板与原厂驱动，请保持 USB 连接。')
   await device.open()
   info=await check()
   busy=false
   const restore=info==='restore'
   $('current').textContent=restore?'Orbit 128 · 已安装':'CyberBrick RC · 原厂'
   state('主板已连接',restore?'原厂启动备份校验通过。恢复后会保留发牌机文件和网络设置。':'原厂驱动校验通过。请保持外设断开，写入期间不要拔出 USB。','ok')
   buttons(restore?'恢复原厂启动':info==='resume'?'重新启用 Orbit 128':'安装 '+$('version').value)
   return
  }
  const restore=info==='restore'
  if(!await ask(restore?'恢复原厂启动？':'安装 Orbit 128？',restore?'重新上电后将运行原厂 RC 程序。主板仍保留发牌机数据。':'请确认已断开电池、电机和舵机。写入完成后需要重新插拔 USB。'))return
  step(1)
  buttons(restore?'正在恢复':'正在安装')
  state('USB 已连接','请保持此页面打开，暂时不要拔出 USB。','ok')
  progress('复核主板',1)
  assert(await check()===info,'主板状态变化，请重新连接。')
  if(info==='install')await install()
  await activate(restore)
  await release()
  log('启动入口校验通过，串口已关闭')
  progress('写入校验完成',100)
  step(2)
  $('current').textContent=restore?'RC · 待重新上电':'Orbit 128 · 待重新上电'
  state('可以拔线',restore?'请拔下再接入 USB，确认已恢复原厂 RC 启动。':'请重新插拔 USB。首次安装后连接 Dealer-V2，密码 88888888，打开 http://192.168.4.1/ 核对版本。','ok')
  busy=false
  buttons('重新连接')
 }catch(e){
  if(e.name==='NotFoundError'&&!device)return
  await release()
  const text=e.name==='NetworkError'?'串口被占用或已断开。请关闭其他串口工具，再重新插拔主板。':e.message
  log(text)
  $('current').textContent='未确认'
  state('操作已停止',text+' 重新插拔后再检测。','bad')
  busy=false
  buttons('重新连接')
 }finally{busy=false}
}
$('action').onclick=action
$('release').onclick=async()=>{
 busy=true
 buttons('正在断开')
 await release()
 $('current').textContent='等待检测'
 state('USB 未连接','请重新插拔 USB，让主板恢复运行。')
 busy=false
 buttons('连接主板')
}
window.addEventListener('beforeunload',e=>{if(device){e.preventDefault();e.returnValue=true}})
if(!navigator.serial||!isSecureContext||!crypto.subtle){
 $('action').disabled=true
 state('无法访问 USB','请使用电脑 Chrome 或 Edge，打开本地 HTML 文件或 HTTPS 页面。','bad')
}
