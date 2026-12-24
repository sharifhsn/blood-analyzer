; A run button beside each test. The title goes to the task in tasks.json, so skip
; titles with escapes: they arrive in pieces.
((test_item
  "test" @run
  (string . (string_content) @title .))
  (#set! tag blood-test))
