// Optional compact annotations. Only read the active Blood server's hover,
// never a workspace-wide set of hover providers or arbitrary Markdown links.
function summarize(text) {
  const sig = text.match(/^`{3,}blood\n([\s\S]+?)\n`{3,}/)
  if (!sig || !/\bfn\s/.test(sig[1])) return []
  const result = []
  for (const effect of sig[1].matchAll(/\b(needs|fails)\s*\{([^{}]+)\}/g)) {
    result.push(effect[1]+' '+effect[2].trim().replace(/\s+/g,' '))
  }
  const contract = sig[1].match(/\brequires\s+(.+)$/)
  if (contract) result.push('requires '+contract[1])
  const end = text.slice(sig[0].length).split('\n\n')
  for (let i=end.length-1; i>=0; --i) {
    const row = end[i].match(/^\*\*(May change|May read|Result may borrow)\*\* (`[^`\n]+`(?:, `[^`\n]+`)*(?:, …)?)$/)
    if (!row) break
    if (row[1]!=='May read') result.unshift((row[1]==='May change'?'may change ':'may borrow ')+row[2].replaceAll('`',''))
  }
  return result
}

function register(client, folder) {
  const vscode = require('vscode')
  return vscode.languages.registerInlayHintsProvider({
    scheme:'file',language:'blood',pattern:new vscode.RelativePattern(folder,'**/*.blood')
  }, {
    async provideInlayHints(doc, range, token) {
      if (!vscode.workspace.getConfiguration('bloodAnalyzer',doc.uri).get('functionHints',false)) return []
      const version = doc.version
      const hints = []
      let remaining = 48
      for (let i=range.start.line;i<=range.end.line && i<doc.lineCount;++i) {
        const line = doc.lineAt(i)
        const match = line.text.match(/^\s*(?:(?:pub|priv)\s+)?fn\s+([\w.]+)/)
        if (!match || !range.contains(line.range.end)) continue
        if (token.isCancellationRequested || version!==doc.version || !client.isRunning()) return []
        if (remaining--<=0) break
        const hover = await client.sendRequest('textDocument/hover',{
          textDocument:{uri:doc.uri.toString()},position:{line:i,character:match[0].length-1}
        },token)
        if (version!==doc.version || token.isCancellationRequested) return []
        const parts = summarize(hover?.contents?.value || '')
        if (!parts.length) continue
        const label = parts.join(' · ')
        const hint = new vscode.InlayHint(line.range.end,label.length>85?label.slice(0,82)+'…':label)
        hint.paddingLeft = true
        hint.tooltip = parts.join('\n')
        hints.push(hint)
      }
      return hints
    }
  })
}
module.exports = {register,summarize}
