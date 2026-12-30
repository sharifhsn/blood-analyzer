const vscode = require('vscode')
const {LanguageClient} = require('vscode-languageclient/node')
const fs = require('node:fs')
const path = require('node:path')
const {install} = require('./install.cjs')
const clients = new Map()
let pending
let storage

async function server() {
  const custom = vscode.workspace.getConfiguration('bloodAnalyzer').get('serverPath', '').trim()
  if (custom) {
    if (!path.isAbsolute(custom)) throw Error('bloodAnalyzer.serverPath must be an absolute compiler path.')
    await fs.promises.access(custom, fs.constants.X_OK)
    return fs.promises.realpath(custom)
  }
  if (!pending) {
    pending = vscode.window.withProgress({
      location: vscode.ProgressLocation.Window, title: 'Preparing Blood Analyzer'
    }, () => install(storage)).finally(() => { pending = undefined })
  }
  return pending
}
function environment(command) {
  const store = path.join(path.dirname(command), 'std-store')
  const env = {...process.env}
  if (fs.existsSync(path.join(store,'sysroot.k2'))) env.BLOOD_STD_STORE = store
  return env
}
function projectFor(uri) {
  const folder = vscode.workspace.getWorkspaceFolder(uri)
  if (!folder) return null
  let dir = path.dirname(uri.fsPath), pkg
  for (;;) {
    if (fs.existsSync(path.join(dir,'workspace.blood'))) return dir
    if (!pkg && fs.existsSync(path.join(dir,'package.blood'))) pkg = dir
    if (dir === folder.uri.fsPath || path.dirname(dir) === dir) break
    dir = path.dirname(dir)
  }
  return pkg || folder.uri.fsPath
}

function preferences(uri) {
  const config = vscode.workspace.getConfiguration('bloodAnalyzer',uri)
  return {
    standardLibrary:true,
    functionHints:config.get('functionHints',false),
    callHints:config.get('callHints',false),
    referenceLens:config.get('referenceLens',false),
    typeHints:config.get('typeHints',true),
    parameterHints:config.get('parameterHints',true),
    callSnippets:config.get('callSnippets',true)
  }
}

// Keep command arguments small. Ask for locations only when the user
// opens the lens, and reject results if its document has changed.
async function showReferences(target) {
  if (!target || typeof target.uri !== 'string' || !target.position) return
  const doc = vscode.workspace.textDocuments.find(d => d.uri.toString() === target.uri &&
    d.languageId === 'blood' && d.version === target.version)
  if (!doc) return
  const {line,character} = target.position
  if (!Number.isInteger(line) || !Number.isInteger(character) || line < 0 || character < 0 ||
      line >= doc.lineCount || character > doc.lineAt(line).text.length) return
  const position = new vscode.Position(line,character)
  const refs = await vscode.commands.executeCommand('vscode.executeReferenceProvider',doc.uri,position)
  if (doc.isClosed || doc.version !== target.version || !refs?.length) return
  const uses = refs.filter(r => r.uri.toString() !== target.uri || !r.range.contains(position))
  if (uses.length) await vscode.commands.executeCommand('editor.action.showReferences',doc.uri,position,uses)
}

// Resolve only virtual names issued by the compiler. No network or
// filesystem fallback, even for a hand-written URI.
async function provideTextDocumentContent(uri, token) {
  const key = uri.toString()
  if (!/^blood-std:\/[0-9a-f]{64}\/[a-zA-Z0-9_.]+\.blood$/.test(key)) return
  for (const {client} of clients.values()) {
    if (token.isCancellationRequested) return
    if (!client?.isRunning() || !client.initializeResult?.capabilities?.experimental?.bloodAnalyzerLibrary) continue
    const text = await client.sendRequest('blood/standardLibrary',{textDocument:{uri:key}},token)
    if (typeof text === 'string') return text
  }
}

async function start(doc) {
  if (doc.languageId !== 'blood' || doc.uri.scheme !== 'file') return
  const cwd = projectFor(doc.uri)
  if (!cwd || clients.has(cwd)) return
  const state = {}
  clients.set(cwd, state)
  try {
    const command = await server()
    if (clients.get(cwd) !== state) return
    const folder = {uri:vscode.Uri.file(cwd), name:path.basename(cwd), index:0}
    state.command = command
    state.watchers = ['**/*.blood','blood-lint.json'].map(pattern =>
      vscode.workspace.createFileSystemWatcher(new vscode.RelativePattern(folder,pattern)))
    state.client = new LanguageClient('bloodAnalyzer', 'Blood Analyzer ('+folder.name+')',
      {command, args:['lsp'], options:{cwd, env:environment(command)}},
      {
        workspaceFolder:folder,
        synchronize:{fileEvents:state.watchers},
        initializationOptions:{bloodAnalyzer:preferences(doc.uri)},
        documentSelector:[{scheme:'file', language:'blood', pattern:{baseUri:folder.uri.toString(),pattern:'**/*.blood'}}],
        diagnosticCollectionName:'blood-analyzer',
        initializationFailedHandler:()=>false
      })
    await state.client.start()
    const caps = state.client.initializeResult?.capabilities
    if (clients.get(cwd) === state && caps && !caps.referencesProvider &&
        !vscode.workspace.getConfiguration('bloodAnalyzer').get('serverPath', '').trim()) {
      vscode.window.showWarningMessage(
        'Blood Analyzer features are unavailable in '+folder.name+'. Check the project toolchain pin and update Blood Analyzer.')
    }
    // Older installations supply function hints by hovering visible declarations.
    if (clients.get(cwd) === state && !caps?.experimental?.bloodAnalyzerHints) {
      state.hints = require('./footprints.cjs').register(state.client,folder)
    }
  } catch (e) {
    if (clients.get(cwd) !== state) return
    clients.delete(cwd)
    state.watchers?.forEach(w => w.dispose())
    if (state.client) await state.client.dispose().catch(()=>{})
    vscode.window.showErrorMessage('Blood Analyzer could not start. '+e.message, 'Retry')
      .then(choice => { if (choice) return start(doc) })
  }
}

async function stop() {
  const previous = [...clients.values()]
  clients.clear()
  for (const state of previous) {
    state.hints?.dispose()
    state.watchers?.forEach(w => w.dispose())
  }
  await Promise.allSettled(previous.map(s=>s.client?.dispose()))
}

exports.activate = async ctx => {
  storage = ctx.globalStorageUri.fsPath
  if (vscode.extensions.getExtension('sharif-local.blood-compiler')) {
    vscode.window.showWarningMessage('Disable the local Blood Compiler extension and reload to use Blood Analyzer.')
    return
  }
  const open = () => Promise.all(vscode.workspace.textDocuments.map(start))
  const restart = async () => { await stop(); await open() }
  const register = (id, fn) => vscode.commands.registerCommand('bloodAnalyzer.'+id,fn)
  ctx.subscriptions.push(require('./tests.cjs').register({projectFor,server,environment}),
    vscode.workspace.registerTextDocumentContentProvider('blood-std',{provideTextDocumentContent}),
    vscode.workspace.onDidOpenTextDocument(start),
    vscode.workspace.onDidChangeConfiguration(e => {
      if (e.affectsConfiguration('bloodAnalyzer')) return restart()
    }),
    vscode.workspace.onDidChangeWorkspaceFolders(restart),
    register('restart',restart),
    register('showReferences',showReferences),
    register('inspect',()=>vscode.commands.executeCommand('editor.action.showHover')),
    register('status',()=>{
      const lines = [...clients].map(([cwd,s]) =>
        (s.client?.isRunning()?'Running':s.client?'Starting':'Preparing')+' · '+cwd+' · '+(s.command||''))
      return vscode.window.showInformationMessage(lines.join('\n') || 'Open a folder containing a Blood project and select a .blood file.')
    }))
  await open()
}
exports.deactivate = stop
