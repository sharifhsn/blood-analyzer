const {test} = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const {summarize} = require('../vscode/footprints.cjs')

for (const [name, expected] of [
  ['mutation', ['may change inbox.reads']],
  ['borrow', ['may borrow s']],
  ['precondition', ['requires n < 100']]
]) {
  test('inline hint from ' + name + ' hover', () => {
    const file = path.join(__dirname, 'hover', name + '.txt')
    const hover = fs.readFileSync(file, 'utf8').split(/\r?\n===\r?\n/)[1].trimEnd()
    assert.deepEqual(summarize(hover), expected)
  })
}

test('shows both effects and omits read paths', () => {
  const text = '```blood\npub fn emit(text: str) needs { std.sys.Stdio } fails { std.sys.IoError }\n```\n\n**May read** `text`'
  assert.deepEqual(summarize(text), ['needs std.sys.Stdio', 'fails std.sys.IoError'])
})

test('ignores non-function hovers and unrelated Markdown', () => {
  assert.deepEqual(summarize(''), [])
  assert.deepEqual(summarize('**May change** `inbox.reads`'), [])
  assert.deepEqual(summarize('```blood\npub struct Inbox\n```\n\n**May change** `x`'), [])
})
