// Run Blood tests from the editor. The packaged server is a complete compiler, so
// `blood test --json` supplies the results.
const {spawn} = require('node:child_process')
const path = require('node:path')

// A title as Blood reads it: `\"` and `$$` stand for one character.
function title(raw) {
  return raw.replace(/\\(["\\])/g,'$1').replace(/\$\$/g,'$')
}

function findTests(text) {
  const namespace = text.match(/^\s*namespace\s+([\w.]+)/m)?.[1]
  const tests = []
  text.split(/\r?\n/).forEach((line,at) => {
    const match = line.match(/^\s*test\s+"((?:[^"\\]|\\.)*)"/)
    if (match) tests.push({label:title(match[1]), name:(namespace?namespace+'.':'')+title(match[1]), line:at})
  })
  return tests
}

// The function or type around `line`, by its full name. Methods inside an `impl` have none of their own.
function declarationAt(text, line) {
  const lines = text.split(/\r?\n/)
  for (let at = Math.min(line,lines.length-1); at>=0; at--) {
    // Only a declaration starts at the left edge, apart from the `)` of a long signature.
    if (/^(\s|\)|$)/.test(lines[at])) continue
    if (at===line && lines[at].startsWith('}')) continue
    // One that closes above the cursor does not hold it.
    if (at<line && /\}\s*$/.test(lines[at])) return
    const match = lines[at].match(/^(?:@\w[\w.]*(?:\([^)]*\))?\s+)*(?:(?:pub|priv|linear|extern|unsafe)\s+)*(\w+)\s+([\w.]+)/)
    if (!match || !['fn','struct','enum'].includes(match[1])) return
    const namespace = text.match(/^\s*namespace\s+([\w.]+)/m)?.[1]
    return (namespace?namespace+'.':'')+match[2]
  }
}

// What one entry of the report says about its test.
function outcome(choice) {
  if (!choice) return {state:'errored', message:'Blood did not run this test. Check the file for errors.'}
  const seen = choice.observation
  // "[check] rejected type_mismatch: expected `str`, found `u64` (demo.greets) at main.blood:10:18"
  const broken = (choice.refusal||'').match(/^\[\w+\] rejected \w+: ([\s\S]+?) \([^()]*\) at ([^\s:]+\.blood):(\d+)/)
  if (broken) return {state:'errored', message:'Does not compile: '+broken[1], file:broken[2], line:Number(broken[3])-1, output:choice.refusal}
  if (choice.refusal || !seen) return {state:'errored', message:choice.refusal || 'Blood did not run this test.'}
  if (seen.stop==='Complete') return {state:'passed', output:seen.stdout}
  const detail = seen.detail.split('\nbacktrace:')[0].trim()
  const place = detail.match(/(?:\(| at )([^\s():]+\.blood):(\d+)/)
  const [first,...rest] = detail.split('\n')
  const trap = first.match(/^blood trap: (\S+) in .*? at \S+\.blood:\d+: (.+)$/)
  const failed = /^blood failure: assert failed in /.test(first)
  const message = trap ? trap[1].replaceAll('_',' ')+': '+trap[2]
    : failed ? ['Assertion failed',rest.join('\n').trim()].filter(Boolean).join(': ')
    : detail || (seen.stop==='Timeout' ? 'Timed out' : 'Stopped: '+seen.stop)
  return {state:'failed', message, file:place?.[1], line:place ? Number(place[2])-1 : undefined,
    output:[seen.stdout,seen.stderr,seen.detail].filter(Boolean).join('\n')}
}

// Every selected test's outcome, by name. An unreadable report fails them all with what Blood printed.
function outcomes(names, stdout, stderr) {
  let report
  try { report = JSON.parse(stdout) } catch {
    const message = (stderr.trim() || stdout.trim() || 'Blood printed no test report.')
    return new Map(names.map(name => [name,{state:'errored',message}]))
  }
  const choices = new Map((report.choices||[]).map(c => [c.name,c]))
  const refused = (report.refusals||[]).map(r => r.name+': '+r.why).join('\n')
  return new Map(names.map(name => {
    const result = outcome(choices.get(name))
    if (!choices.has(name) && refused) result.message = refused
    return [name,result]
  }))
}

// The outcome of every test that reaches a function, or why Blood ran none.
function reached(stdout, stderr) {
  let report
  try { report = JSON.parse(stdout) } catch { return {results:new Map(), problem:stderr.trim() || 'Blood printed no test report.'} }
  const results = new Map((report.choices||[]).map(c => [c.name,outcome(c)]))
  const why = (report.refusals||[]).map(r => r.why).filter(w => w!=='no matching tests')
  if (results.size || !why.length) return {results}
  if (why.every(w => w==='unknown test target')) return {results, problem:'Blood does not know this name yet. Save the file and check it for errors.'}
  return {results, problem:why[0].split('\n')[0]}
}

function runBlood(command, args, options, token) {
  return new Promise((resolve,reject) => {
    const child = spawn(command,args,options)
    const out = [], err = []
    child.stdout.on('data',b => out.push(b))
    child.stderr.on('data',b => err.push(b))
    const cancel = token.onCancellationRequested(() => child.kill())
    child.on('error',e => { cancel.dispose(); reject(e) })
    child.on('close',() => { cancel.dispose(); resolve([Buffer.concat(out).toString(),Buffer.concat(err).toString()]) })
  })
}

// `projectFor(uri)` gives the folder to run in, `server()` the compiler, `environment(command)` its variables.
function register({projectFor, server, environment}) {
  const vscode = require('vscode')
  const controller = vscode.tests.createTestController('bloodAnalyzer','Blood')
  const names = new WeakMap()
  const update = (uri,text) => {
    const found = findTests(text)
    if (!found.length) return controller.items.delete(uri.toString())
    let file = controller.items.get(uri.toString())
    if (!file) {
      file = controller.createTestItem(uri.toString(),vscode.workspace.asRelativePath(uri),uri)
      controller.items.add(file)
    }
    file.children.replace(found.map(test => {
      const item = controller.createTestItem(test.name,test.label,uri)
      item.range = new vscode.Range(test.line,0,test.line,0)
      names.set(item,test.name)
      return item
    }))
  }
  const read = doc => {
    if (doc.languageId==='blood' && doc.uri.scheme==='file' && projectFor(doc.uri)) update(doc.uri,doc.getText())
  }
  const scan = async () => {
    for (const uri of await vscode.workspace.findFiles('**/*.blood','**/{.blood,node_modules,target}/**',2000)) {
      if (!projectFor(uri) || vscode.workspace.textDocuments.some(d => d.uri.toString()===uri.toString())) continue
      update(uri,Buffer.from(await vscode.workspace.fs.readFile(uri)).toString('utf8'))
    }
  }
  controller.resolveHandler = item => item ? undefined : scan()
  controller.refreshHandler = scan

  const show = (run, item, result) => {
    if (result.output) run.appendOutput(result.output.replace(/\r?\n/g,'\r\n')+'\r\n',undefined,item)
    if (result.state==='passed') return run.passed(item)
    const message = new vscode.TestMessage(result.message)
    const same = result.file && item.uri.fsPath.endsWith(path.sep+path.normalize(result.file))
    message.location = new vscode.Location(item.uri,same ? new vscode.Position(result.line,0) : item.range.start)
    run[result.state](item,message)
  }
  // Blood follows calls, so it finds the tests that reach a function through others too.
  const reach = async () => {
    const editor = vscode.window.activeTextEditor
    const cwd = editor?.document.languageId==='blood' && projectFor(editor.document.uri)
    const name = cwd && declarationAt(editor.document.getText(),editor.selection.active.line)
    if (!name) return vscode.window.showInformationMessage('Put the cursor in a function, struct or enum first.')
    if (editor.document.isDirty && !await editor.document.save()) return
    await vscode.window.withProgress({location:vscode.ProgressLocation.Notification,title:'Running the tests that reach '+name,cancellable:true}, async (_,token) => {
      const command = await server()
      const [out,err] = await runBlood(command,['test',name,'--json'],{cwd,env:environment(command)},token)
      if (token.isCancellationRequested) return
      const {results,problem} = reached(out,err)
      if (problem) return void vscode.window.showErrorMessage(problem)
      if (!results.size) return void vscode.window.showInformationMessage('No test reaches '+name+'.')
      await scan()
      const items = []
      controller.items.forEach(file => { if (projectFor(file.uri)===cwd) file.children.forEach(item => { if (results.has(names.get(item))) items.push(item) }) })
      const run = controller.createTestRun(new vscode.TestRunRequest(items))
      for (const item of items) show(run,item,results.get(names.get(item)))
      run.end()
      const failed = [...results.values()].filter(r => r.state!=='passed').length
      const all = results.size===1 ? '1 test reaches ' : results.size+' tests reach '
      const text = all+name+'. '+(failed ? failed+' failed.' : results.size===1 ? 'It passed.' : 'All passed.')
      // Not awaited, so the progress message goes away.
      failed ? void vscode.window.showWarningMessage(text) : void vscode.window.showInformationMessage(text)
    })
  }

  const run = async (request, token) => {
    const left = new Set((request.exclude||[]).map(i => i.id+i.uri))
    const chosen = []
    const add = item => {
      if (left.has(item.id+item.uri)) return
      if (names.has(item)) chosen.push(item)
      else item.children.forEach(add)
    }
    if (request.include) request.include.forEach(add)
    else { await scan(); controller.items.forEach(add) }
    const run = controller.createTestRun(request)
    const projects = new Map()
    for (const item of chosen) {
      const cwd = projectFor(item.uri)
      if (!projects.has(cwd)) projects.set(cwd,[])
      projects.get(cwd).push(item)
      run.enqueued(item)
    }
    try {
      for (const [cwd,items] of projects) {
        if (token.isCancellationRequested) break
        items.forEach(item => run.started(item))
        const wanted = [...new Set(items.map(item => names.get(item)))]
        let results
        try {
          const command = await server()
          const args = ['test',...wanted.flatMap(name => ['-k',name]),'--exact','--all-reaching','--json']
          const [out,err] = await runBlood(command,args,{cwd,env:environment(command)},token)
          results = outcomes(wanted,out,err)
        } catch (e) {
          results = new Map(wanted.map(name => [name,{state:'errored',message:e.message}]))
        }
        if (token.isCancellationRequested) { items.forEach(item => run.skipped(item)); break }
        for (const item of items) show(run,item,results.get(names.get(item)))
      }
    } finally { run.end() }
  }
  controller.createRunProfile('Run',vscode.TestRunProfileKind.Run,run,true)
  vscode.workspace.textDocuments.forEach(read)
  return vscode.Disposable.from(controller,
    vscode.commands.registerCommand('bloodAnalyzer.testReaching',() => reach().catch(e => vscode.window.showErrorMessage(e.message))),
    vscode.workspace.onDidOpenTextDocument(read),
    vscode.workspace.onDidChangeTextDocument(e => read(e.document)),
    vscode.workspace.onDidDeleteFiles(e => e.files.forEach(uri => controller.items.delete(uri.toString()))))
}
module.exports = {register,findTests,outcome,outcomes,declarationAt,reached}
