const sleep=ms=>new Promise(r=>setTimeout(r,ms))
const enc=new TextEncoder()
function assert(ok,text){if(!ok)throw Error(text)}
async function bounded(p,ms){
 let timer
 try{return await Promise.race([p,new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('USB 通信超时。请重新插拔主板并重试。')),ms)})])}
 finally{clearTimeout(timer)}
}
class Serial {
 constructor(port){this.port=port;this.buffer='';this.decoder=new TextDecoder()}
 async open(){
  await this.port.open({baudRate:115200,bufferSize:8192})
  this.reader=this.port.readable.getReader()
  this.writer=this.port.writable.getWriter()
  await sleep(220)
  await this.send('\r\x03\x03')
  await sleep(150)
  await this.send('\r\x01')
  await this.until('raw REPL; CTRL-B to exit\r\n>',5500)
 }
 async send(data){
  const bytes=enc.encode(data)
  for(let offset=0;offset<bytes.length;offset+=128){
   if(offset)await sleep(5)
   await bounded(this.writer.write(bytes.subarray(offset,offset+128)),4000)
  }
 }
 async until(token,ms=7000){
  const deadline=Date.now()+ms
  for(;;){
   const i=this.buffer.indexOf(token)
   if(i>=0){
    const result=this.buffer.slice(0,i)
    this.buffer=this.buffer.slice(i+token.length)
    return result
   }
   assert(this.buffer.length<16384,'串口响应超长，已停止。')
   const left=deadline-Date.now()
   assert(left>0,'主板响应超时。')
   const {done,value}=await bounded(this.reader.read(),left)
   assert(!done,'USB 已断开。')
   this.buffer+=this.decoder.decode(value,{stream:true})
  }
 }
 async run(code){
  await this.send(code+'\x04')
  const reply=await this.until('\x04',12000)
  const err=await this.until('\x04')
  await this.until('>')
  assert(reply.startsWith('OK'),'主板未确认命令。')
  if(err.trim())throw Error('主板返回 '+err.trim().split('\n').pop().slice(0,120))
  return reply.slice(2).trim()
 }
 async close(){
  try{if(this.reader)await this.reader.cancel()}catch{}
  try{this.reader?.releaseLock()}catch{}
  try{this.writer?.releaseLock()}catch{}
  try{await bounded(this.port.close(),2000)}catch{}
 }
}
