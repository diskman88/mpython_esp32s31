// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict'
import test from 'node:test'
import { decode, program, runSteps, verdict } from './run.mjs'

function fixture() {
  const events = ['inspect', 'python', 'storage', 'write-read', 'file-cleanup'].map(name => ({ name, status: 'PASS' }))
  const sent = []
  const record = (name, status, data) => events.push({ name, status, data })
  const device = { python: { execute: async ({ source }) => {
    sent.push(source)
    const tag = source.match(/print\("(S31_[0-9a-f]+)"/)[1]
    return { ok: true, output: tag + '[true,1]\r\n' }
  } } }
  return { device, record, events, sent }
}

test('a completed transport alone is insufficient', () => {
  for (const output of ['', 'Traceback (most recent call last):\ntag[true,1]', 'tag[true,1]\ntag[true,2]', 'tag[1,2]']) {
    assert.throws(() => decode({ output, ok: true }, 'tag'))
  }
  assert.deepEqual(decode({ output: 'tag[false,"ESP_FAIL"]', ok: true }, 'tag'), [false, 'ESP_FAIL'])
  assert.throws(() => program('M3', 'tag'))
})

test('default run cannot start IO, camera, audio or motors and cannot pass the station', async () => {
  const f = fixture()
  await runSteps(f.device, false, assert.fail, f.record)
  assert.equal(verdict(f.events), 'INCOMPLETE')
  assert.equal(f.sent.length, 8)
  assert.doesNotMatch(f.sent.join(''), /set_speed|import sensor|import audio|Pin.OUT/)
})

test('only complete verified runs pass', async () => {
  const f = fixture()
  await runSteps(f.device, true, async () => true, f.record)
  assert.equal(verdict(f.events), 'PASS')
  assert.equal(verdict(f.events.slice(1)), 'INCOMPLETE')
  assert.equal(f.sent.filter(s => s.includes('board.motor.set_speed')).length, 2)
})

test('operator rejection blocks further motion', async () => {
  const f = fixture()
  let count = 0
  await assert.rejects(runSteps(f.device, true, async name => name !== 'M1' || ++count === 1, f.record), /motor stop/)
  assert.equal(verdict(f.events), 'FAIL')
  assert.equal(f.sent.some(s => s.includes('value = motor(2)')), false)
})

test('declining a fixture prevents dispatch', async () => {
  const f = fixture()
  await runSteps(f.device, true, async name => !['loopback', 'M1', 'M2'].includes(name), f.record)
  assert.equal(verdict(f.events), 'INCOMPLETE')
  assert.doesNotMatch(f.sent.join(''), /set_speed|Pin.OUT/)
})
