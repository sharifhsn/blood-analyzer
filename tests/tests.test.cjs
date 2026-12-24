const {test} = require('node:test')
const assert = require('node:assert/strict')
const {findTests,outcome,outcomes} = require('../vscode/tests.cjs')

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
