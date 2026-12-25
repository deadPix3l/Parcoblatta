;; test plugin for test_extism.py; extism loads the text format directly
(module
  (import "extism:host/env" "input_length" (func $input_length (result i64)))
  (import "extism:host/env" "input_load_u8" (func $input_load_u8 (param i64) (result i32)))
  (import "extism:host/env" "alloc" (func $alloc (param i64) (result i64)))
  (import "extism:host/env" "length" (func $length (param i64) (result i64)))
  (import "extism:host/env" "store_u8" (func $store_u8 (param i64 i32)))
  (import "extism:host/env" "output_set" (func $output_set (param i64 i64)))
  (import "extism:host/env" "config_get" (func $config_get (param i64) (result i64)))
  (import "extism:host/env" "http_request" (func $http_request (param i64 i64) (result i64)))
  (memory (export "memory") 1)

  ;; copy the input into a new block
  (func $input (result i64)
    (local $i i64) (local $n i64) (local $p i64)
    (local.set $n (call $input_length))
    (local.set $p (call $alloc (local.get $n)))
    (block $done
      (loop $next
        (br_if $done (i64.ge_u (local.get $i) (local.get $n)))
        (call $store_u8
          (i64.add (local.get $p) (local.get $i))
          (call $input_load_u8 (local.get $i)))
        (local.set $i (i64.add (local.get $i) (i64.const 1)))
        (br $next)))
    (local.get $p))

  (func $output (param $p i64)
    (call $output_set (local.get $p) (call $length (local.get $p))))

  (func (export "echo") (result i32)
    (call $output (call $input))
    (i32.const 0))

  ;; input is a config key, output is its value
  (func (export "config") (result i32)
    (call $output (call $config_get (call $input)))
    (i32.const 0))

  ;; input is an extism HTTP request as JSON, output is the response body
  (func (export "http") (result i32)
    (call $output (call $http_request (call $input) (i64.const 0)))
    (i32.const 0))

  ;; fails if memory can't grow by 100 pages
  (func (export "grow") (result i32)
    (i32.eq (memory.grow (i32.const 100)) (i32.const -1)))

  (func (export "spin") (result i32)
    (loop $forever (br $forever))
    (i32.const 0)))
