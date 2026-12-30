// Use with the extension test runner and a disposable 'blood new demo' project.
const vscode=require('vscode')
const assert=require('node:assert/strict')
const wait=ms=>new Promise(r=>setTimeout(r,ms))
async function until(label,f) {
  for(let i=0;i<450;i++){
    const v=await f()
    if(v){console.log('VERIFIED '+label);return v}
    await wait(200)
  }
  throw Error('No result for '+label)
}
exports.run=async()=>{
  const file=vscode.Uri.joinPath(vscode.workspace.workspaceFolders[0].uri,'main.blood')
  const doc=await vscode.workspace.openTextDocument(file)
  await vscode.window.showTextDocument(doc)
  assert.equal(doc.languageId,'blood')
  const ext=id=>vscode.extensions.getExtension(id)
  await until('automatic activation',()=>ext('sharifhsn.blood-analyzer')?.isActive)
  const pos=new vscode.Position(7,30)
  const query=(command,...args)=>vscode.commands.executeCommand('vscode.execute'+command+'Provider',file,...args)
  await until('symbols',async()=>(await query('DocumentSymbol')).some(x=>x.name==='greet'))
  const hover=await query('Hover',pos)
  const defs=await query('Definition',pos)
  console.log('Providers',hover.length,defs.length)
  assert.equal(hover.length,1)
  assert.equal(defs.length,1)
  assert.match(hover[0].contents.map(x=>x.value||x).join(" "), /greet\(\) -> str/)
  assert.equal((defs[0].range||defs[0].targetRange).start.line,2)
  console.log('VERIFIED hover and definition')
  const refs=await query('Reference',pos)
  assert.ok(refs.some(r=>r.range.start.line===7))
  assert.ok(refs.some(r=>r.range.start.line===11))
  const items=await vscode.commands.executeCommand('vscode.executeCompletionItemProvider',file,new vscode.Position(7,30))
  assert.ok(items.items.some(i=>i.label==='greet'||i.label.label==='greet'))
  console.log('VERIFIED completion and references')
  // The extension must be able to open the exact virtual URI the server returned.
  const stdAt=doc.lineAt(7).text.indexOf('write_out')
  assert.ok(stdAt>=0)
  const [location]=await query('Definition',new vscode.Position(7,stdAt+1))
  const target=location.uri||location.targetUri
  assert.equal(target.scheme,'blood-std')
  const lib=await vscode.workspace.openTextDocument(target)
  assert.equal(lib.languageId,'blood')
  assert.equal(lib.getText(location.range||location.targetSelectionRange),'write_out')
  console.log('VERIFIED read-only standard library navigation')
  const original=doc.lineAt(3).text
  const replace=async (value,line=3)=>{
    const e=new vscode.WorkspaceEdit()
    e.replace(file,doc.lineAt(line).range,value)
    assert(await vscode.workspace.applyEdit(e))
  }
  const diagnostics=()=>vscode.languages.getDiagnostics(file)
  await replace('    true')
  await until('unsaved compiler diagnostic',()=>diagnostics().some(d=>d.source==='blood'&&d.message.includes('type_mismatch')))
  await replace(original)
  await until('cleared compiler diagnostic',()=>!diagnostics().length)
  const call=doc.lineAt(7).text
  await replace('    let spare: u64 = 42; std.sys.Stdio.write_out("demo")?',7)
  for (const rule of ['unused_local','unwired_export']) {
    await until(rule,()=>diagnostics().some(d=>d.code===rule&&d.severity===vscode.DiagnosticSeverity.Warning))
  }
  await replace(call,7)
  await until('cleared lint warnings',()=>!diagnostics().length)
  // A misspelled call: apply the fix the server offers and expect the original line back.
  await replace(call.replace('greet(','gret('),7)
  await until('misspelled name',()=>diagnostics().some(d=>d.code==='unbound_name'))
  const at=new vscode.Position(7,doc.lineAt(7).text.indexOf('gret(')+1)
  const fixes=await vscode.commands.executeCommand('vscode.executeCodeActionProvider',file,new vscode.Range(at,at))
  const fix=fixes.find(f=>f.title==='Change to greet')
  assert.ok(fix,fixes.map(f=>f.title).join(', '))
  assert(await vscode.workspace.applyEdit(fix.edit))
  assert.equal(doc.lineAt(7).text,call)
  await until('quick fix',()=>!diagnostics().length)
  const [greet]=await vscode.commands.executeCommand('vscode.prepareCallHierarchy',file,new vscode.Position(2,8))
  const callers=await vscode.commands.executeCommand('vscode.provideIncomingCalls',greet)
  assert.ok(callers.some(c=>c.from.name==='main'),callers.map(c=>c.from.name).join(', '))
  const [grown]=await vscode.commands.executeCommand('vscode.executeSelectionRangeProvider',file,[pos])
  assert.ok(grown.parent?.range.contains(grown.range))
  console.log('VERIFIED callers and selection')
  // Two lines out of place: a selection moves one of them, the whole file both.
  const names=[2,3].map(n=>doc.lineAt(n).text)
  await replace('  '+names[0],2)
  await replace('  '+names[1].trim(),3)
  const options={tabSize:4,insertSpaces:true}
  const part=await query('FormatRange',doc.lineAt(3).range,options)
  const whole=await query('FormatDocument',options)
  assert.deepEqual([part.length,whole.length],[1,2])
  const tidy=new vscode.WorkspaceEdit()
  whole.forEach(e=>tidy.replace(file,e.range,e.newText))
  assert(await vscode.workspace.applyEdit(tidy))
  assert.deepEqual([2,3].map(n=>doc.lineAt(n).text),names)
  console.log('VERIFIED formatting')
  await replace('    let mut a = 1; let mut b = a; '+call.trim(),7)
  await until('old let mut',()=>diagnostics().some(d=>d.code==='old_syntax'))
  const all=await vscode.commands.executeCommand('vscode.executeCodeActionProvider',file,doc.lineAt(7).range,'source.fixAll')
  assert.equal(all.length,1,all.map(f=>f.title).join(', '))
  assert(await vscode.workspace.applyEdit(all[0].edit))
  assert.ok(!doc.lineAt(7).text.includes('mut'),doc.lineAt(7).text)
  await replace(call,7)
  await until('Fix All',()=>!diagnostics().length)
  if(vscode.workspace.getConfiguration('bloodAnalyzer').get('functionHints')) {
    const extra=new vscode.WorkspaceEdit()
    extra.insert(file,doc.lineAt(doc.lineCount-1).range.end,'\npub struct Inbox { pub reads: u64 }\npub fn record(mut inbox: Inbox) { inbox.reads += 1 }\n')
    assert(await vscode.workspace.applyEdit(extra))
    await until('mutation hints',async()=>{
      const hints=await vscode.commands.executeCommand('vscode.executeInlayHintProvider',file,new vscode.Range(0,0,doc.lineCount-1,0))
      return hints.some(h=>h.label.includes('may change inbox.reads')) && !hints.some(h=>h.label.includes('needs '))
    })
  }
  await vscode.commands.executeCommand('workbench.action.files.revert')
  console.log('VERIFIED integrated VS Code')
}
