const fs = require('node:fs/promises')
const path = require('node:path')
const crypto = require('node:crypto')
const {execFile} = require('node:child_process')
const run = require('node:util').promisify(execFile)
const {pipeline} = require('node:stream/promises')
const {createWriteStream,createReadStream} = require('node:fs')
const {version} = require('./package.json')
const hashes = require('./servers.json')
const base = 'https://github.com/sharifhsn/blood-analyzer/releases/download'
async function digest(file) {
  const hash=crypto.createHash('sha256')
  for await (const chunk of createReadStream(file)) hash.update(chunk)
  return hash.digest('hex')
}
async function install(root,download=fetch) {
  const target=process.platform+'-'+process.arch
  const hash=hashes[target]
  if(!hash)throw Error('No prebuilt server for '+target+'. Set bloodAnalyzer.serverPath to a local Blood compiler.')
  const name='blood-analyzer-'+target+'.tar.gz'
  const folder=path.join(root,version+'-'+target+'-'+hash.slice(0,12))
  const exe=path.join(folder,'blood')
  const ready=async()=> {
    try {
      await fs.access(exe,fs.constants.X_OK)
      await fs.access(path.join(folder,'std-store','sysroot.k2'))
      return (await fs.readFile(path.join(folder,'.ready'),'utf8'))===hash
    } catch {return false}
  }
  if(await ready()) return exe
  await fs.mkdir(root,{recursive:true,mode:0o700})
  const staging=await fs.mkdtemp(path.join(root,'.staging-'))
  try {
    const file=path.join(staging,name)
    const response=await download(base+'/v'+version+'/'+name,{signal:AbortSignal.timeout(240000)})
    if(!response.ok||!response.body)throw Error('Server download failed (HTTP '+response.status+').')
    await pipeline(response.body,createWriteStream(file,{flags:'wx',mode:0o600}))
    if(await digest(file)!==hash)throw Error('Server checksum mismatch. Download discarded.')
    await run('/usr/bin/tar',['-xzf',file,'-C',staging],{env:{PATH:'/usr/bin:/bin'}})
    await fs.unlink(file)
    await fs.access(path.join(staging,'std-store','sysroot.k2'))
    await fs.chmod(path.join(staging,'blood'),0o755)
    await fs.writeFile(path.join(staging,'.ready'),hash)
    try { await fs.rename(staging,folder) }
    catch(e){ if(!(await ready()))throw e }
    return exe
  } finally {await fs.rm(staging,{force:true,recursive:true})}
}
module.exports={install}
