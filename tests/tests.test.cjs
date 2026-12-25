const {test} = require('node:test')
const assert = require('node:assert/strict')
const {findTests,outcome,outcomes,declarationAt,reached} = require('../vscode/tests.cjs')

test('finds tests with their full names and lines', () => {
  const text = 'namespace demo.mail\n\ntest "greets" {\n}\n  test "costs $$5 \\"now\\"" (seed: u64) {\n}\n// test "no" {\nlet test = 1\n'
  assert.deepEqual(findTests(text), [
    {label:'greets',name:'demo.mail.greets',line:2},
    {label:'costs $5 "now"',name:'demo.mail.costs $5 "now"',line:4}
  ])
})

const seen = (stop,detail='',stdout='') => ({name:'demo.a',refusal:'',observation:{stop,detail,stdout,stderr:''}})

test('reads passes, failed assertions and traps', () => {
  assert.equal(outcome(seen('Complete')).state, 'passed')
  const failed = outcome(seen('Failed','blood failure: assert failed in demo:demo.greets twice#27b1bd3f1d3b (main.blood:15)\n4 != 3\n'))
  assert.deepEqual([failed.state,failed.message,failed.file,failed.line], ['failed','Assertion failed: 4 != 3','main.blood',14])
  const trap = outcome(seen('Failed','blood trap: bounds_check in demo:demo.traps at main.blood:20: index 2 out of bounds for len 0\nbacktrace:\n  #0 x\n'))
  assert.deepEqual([trap.message,trap.line], ['bounds check: index 2 out of bounds for len 0',19])
  assert.equal(outcome(seen('Timeout')).message, 'Timed out')
})

test('explains tests that did not run', () => {
  const broken = outcome({name:'demo.a',refusal:'[check] rejected type_mismatch: expected `str`, found `u64` (demo.does not compile) at main.blood:10:18 (expr 0)',observation:null})
  assert.deepEqual([broken.state,broken.message,broken.line], ['errored','Does not compile: expected `str`, found `u64`',9])
  assert.equal(outcome({name:'demo.a',refusal:'needs a device',observation:null}).message, 'needs a device')
  const report = JSON.stringify({choices:[seen('Complete')],refusals:[{name:'demo.b',why:'does not compile'}]})
  const found = outcomes(['demo.a','demo.b'],report,'')
  assert.equal(found.get('demo.a').state, 'passed')
  assert.deepEqual(found.get('demo.b'), {state:'errored',message:'demo.b: does not compile'})
  assert.deepEqual(outcomes(['demo.a'],'','error: no package'), new Map([['demo.a',{state:'errored',message:'error: no package'}]]))
})

test('names the declaration around a line', () => {
  const text = 'namespace demo.mail\n\npub struct Tray {\n    n: u64\n}\n\n@inline\npub fn Tray.twice(t: Tray) -> u64 {\n    if t.n > 0 {\n        t.n\n    }\n}\n\ntest "a" {\n    b()\n}\nimpl std.Show for Tray {\n    fn show(t: Tray) {}\n}\n@cold fn f() {}\n'
  const at = line => declarationAt(text,line)
  assert.equal(at(3), 'demo.mail.Tray')
  assert.equal(at(9), 'demo.mail.Tray.twice')
  assert.equal(at(11), 'demo.mail.Tray.twice')
  assert.equal(at(19), 'demo.mail.f')
  assert.deepEqual([at(0),at(12),at(14),at(17)], [undefined,undefined,undefined,undefined])
})

test('a test, a comment or a gap belongs to no function', () => {
  const at = (text,line) => declarationAt(text,line)
  const text = 'fn one() -> u64 { 7 }\n\n/// Two.\ntest "tray" {\n    one()\n}\nfn long(\n    a: u64,\n) -> u64 {\n    a\n}\n'
  assert.deepEqual([0,1,2,3,4,6,7,8,9,10,11].map(n => at(text,n)), ['one',undefined,undefined,undefined,undefined,'long','long','long','long','long',undefined])
})

test('reads which tests reach a function', () => {
  assert.deepEqual([...reached(JSON.stringify({choices:[seen('Complete')],refusals:[]}),'').results.keys()], ['demo.a'])
  assert.deepEqual(reached(JSON.stringify({choices:[],refusals:[{name:'',why:'no matching tests'}]}),''), {results:new Map()})
  assert.match(reached(JSON.stringify({choices:[],refusals:[{name:'demo.f',why:'unknown test target'}]}),'').problem, /does not know this name/)
  assert.equal(reached(JSON.stringify({choices:[],refusals:[{name:'request',why:'[load] rejected syntax_error: no\n --> x'}]}),'').problem, '[load] rejected syntax_error: no')
})
