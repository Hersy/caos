import { mkdtempSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { assert, mockHost, mountWorker, test } from 'orca/testing'
import type { Waiting } from './protocol'
import * as main from './worker'
import { barText, newItems, parseWaiting, ticketUrl } from './waiting'

test('parse, url and bar text', () => {
  assert.deepEqual(parseWaiting('[]'), [])
  assert.equal(parseWaiting('nope'), null)
  assert.equal(ticketUrl('app#7'), undefined)
  assert.equal(ticketUrl('acme/app#7'), 'https://github.com/acme/app/issues/7')
  assert.equal(barText(3), '⚑ 3')
})

test('worker loads waiting.json, drives the bar and answers the panel', async () => {
  const d = mkdtempSync(join(tmpdir(), 'wr-'))
  const item = { ref: 'acme/app#71', step: 's', how_long: '1m', reply: 'r', listed_at: '2026-01-01T00:00:00Z' }
  writeFileSync(join(d, 'waiting.json'), JSON.stringify([item]))
  process.env.CREW_WRANGLER_DIR = d
  const host = mockHost({})
  const worker = await mountWorker(main, { host })
  assert.deepEqual(await worker.request('waiting.get'), { items: [item] })
  const calls = JSON.stringify(host.callsOf('statusBar.update'))
  await worker.deactivate()
  assert.ok(calls.includes('⚑ 1'), calls)
  assert.deepEqual(worker.refusals, [])
})

test('the click command focuses the wrangler terminal', async () => {
  process.env.CREW_WRANGLER_DIR = mkdtempSync(join(tmpdir(), 'wr-'))
  const host = mockHost({
    results: {
      'workspace.list': { workspaces: [{ id: 'w1', kind: 'folder', name: 'WRANGLER · 1 waiting', path: process.env.CREW_WRANGLER_DIR, branch: null, hostId: null }], truncated: false },
      'terminal.list': { terminals: [{ id: 't0', title: 'other' }, { id: 't9', title: 'wrangler' }], truncated: false },
      'terminal.focus': { focused: true }
    }
  })
  const worker = await mountWorker(main, { host })
  const out = await worker.command('wrangler.focus', {})
  const viaRequest = await worker.request('wrangler.focus')
  const focus = JSON.stringify(host.callsOf('terminal.focus'))
  await worker.deactivate()
  assert.deepEqual(viaRequest, { result: 'focused t9' })
  assert.ok(focus.includes('t9'), focus)
  assert.equal(out, 'focused t9')
})

const until = async (ok: () => Promise<boolean>): Promise<void> => {
  const end = Date.now() + 15_000
  while (!(await ok())) {
    if (Date.now() > end) throw new Error('condition not met in 15 s')
    await new Promise((r) => setTimeout(r, 20))
  }
}

const it = (ref: string, step = 's'): Waiting => ({ ref, step, how_long: '', reply: '', listed_at: '' })

test('newItems: only refs absent from the previous list, none on first load', () => {
  const a = it('a#1')
  const b = it('b#2', 'do b')
  assert.deepEqual(newItems([a], [a, b]), [b])
  assert.deepEqual(newItems([a, b], [a, b]), [])
  assert.deepEqual(newItems([a, b], [a]), [])
  assert.deepEqual(newItems(null, [a, b]), [])
})

test('worker notifies once per new ref with the step, not on start or removal', async () => {
  const d = mkdtempSync(join(tmpdir(), 'wr-'))
  const f = join(d, 'waiting.json')
  const a = { ref: 'a#1', step: 'first', how_long: '', reply: '', listed_at: '' }
  const b = { ref: 'b#2', step: 'second', how_long: '', reply: '', listed_at: '' }
  writeFileSync(f, JSON.stringify([a]))
  process.env.CREW_WRANGLER_DIR = d
  const host = mockHost({ results: { 'notifications.show': { delivered: true } } })
  const worker = await mountWorker(main, { host })
  assert.equal(host.callsOf('notifications.show').length, 0)
  const listed = async (): Promise<number> => (await worker.request('waiting.get')).items.length
  writeFileSync(f, JSON.stringify([a, b]))
  await until(async () => (await listed()) === 2)
  writeFileSync(f, JSON.stringify([a]))
  await until(async () => (await listed()) === 1)
  const calls = JSON.stringify(host.callsOf('notifications.show'))
  await worker.deactivate()
  assert.equal(host.callsOf('notifications.show').length, 1)
  assert.ok(calls.includes('second'), calls)
})
