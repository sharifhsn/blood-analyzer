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
  if(vscode.workspace.getConfiguration('bloodAnalyzer').get('functionHints')) {
    const extra=new vscode.WorkspaceEdit()
    extra.insert(file,doc.lineAt(doc.lineCount-1).range.end,'\npub struct Inbox { pub reads: u64 }\npub fn record(mut inbox: Inbox) { inbox.reads += 1 }\n')
    assert(await vscode.workspace.applyEdit(extra))
    await until('mutation and effect hints',async()=>{
      const hints=await vscode.commands.executeCommand('vscode.executeInlayHintProvider',file,new vscode.Range(0,0,doc.lineCount-1,0))
      return hints.some(h=>h.label.includes('may change inbox.reads')) && hints.some(h=>h.label.includes('needs std.sys.Stdio'))
    })
  }
  await vscode.commands.executeCommand('workbench.action.files.revert')
  console.log('VERIFIED integrated VS Code')
}
