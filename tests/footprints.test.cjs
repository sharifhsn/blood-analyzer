const {test} = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const {summarize,shorten} = require('../vscode/footprints.cjs')

for (const [name, expected] of [
  ['mutation', ['may change inbox.reads']],
  ['borrow', []],
  ['precondition', []]
]) {
  test('inline hint from ' + name + ' hover', () => {
    const file = path.join(__dirname, 'hover', name + '.txt')
    const hover = fs.readFileSync(file, 'utf8').split(/\r?\n===\r?\n/)[1].trimEnd()
    assert.deepEqual(summarize(hover), expected)
  })
}

test('omits read paths and effects the signature states', () => {
  const text = '```blood\npub fn emit(text: str) needs { std.sys.Stdio } fails { std.sys.IoError }\n```\n\n**May read** `text`'
  assert.deepEqual(summarize(text), [])
})

test('shows a borrow only when the signature leaves part of it out', () => {
  const hover = from => '```blood\npub fn pick(a: str, b: str) -> view str'+from+'\n```\n\n**Result may borrow** `a`, `b`'
  assert.deepEqual(summarize(hover('')), ['may borrow a, b'])
  assert.deepEqual(summarize(hover(' from { a }')), ['may borrow a, b'])
  assert.deepEqual(summarize(hover(' from { a, b }')), [])
})

test('ignores non-function hovers and unrelated Markdown', () => {
  assert.deepEqual(summarize(''), [])
  assert.deepEqual(summarize('**May change** `inbox.reads`'), [])
  assert.deepEqual(summarize('```blood\npub struct Inbox\n```\n\n**May change** `x`'), [])
})

test('shortens long hints without splitting a character', () => {
  assert.equal(shorten('a'.repeat(85)), 'a'.repeat(85))
  assert.equal(shorten('a'.repeat(86)), 'a'.repeat(82) + '…')
  const cut = shorten('a'.repeat(81) + '🌱' + 'b'.repeat(10))
  assert.ok(cut.isWellFormed())
  assert.equal(cut, 'a'.repeat(81) + '…')
})
