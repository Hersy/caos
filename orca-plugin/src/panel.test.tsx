import { assert, mockHost, mount, test } from 'orca/testing'
import * as panel from './panel'

const item = { ref: 'acme/app#71', step: 'Sign in', how_long: '2 min', reply: 'done', listed_at: '2026-01-01T00:00:00Z' }

test('lists items in order and updates on post', async () => {
  const host = mockHost({ requests: { 'waiting.get': () => ({ items: [item, { ...item, ref: 'app#72' }] }) } })
  const view = await mount(panel, { host })
  assert.ok(view.find({ text: 'acme/app#71' }))
  assert.ok(view.find({ text: 'app#72' }))
  assert.ok(view.find({ text: 'done' }))
  await view.post('waiting.changed', { items: [] })
  assert.ok(view.find({ type: 'EmptyState' }))
  assert.equal(view.find({ text: 'acme/app#71' }), null)
  assert.deepEqual(view.errors, [])
  await view.unmount()
})

test('a ref with an owner links to its ticket, one without is plain text', async () => {
  const host = mockHost({ requests: { 'waiting.get': () => ({ items: [item, { ...item, ref: 'app#72' }] }) } })
  const view = await mount(panel, { host })
  const links = view.findAll({ type: 'Link' })
  assert.equal(links.length, 1)
  assert.equal(links[0]?.props.href, 'https://github.com/acme/app/issues/71')
  assert.ok(view.find({ text: 'app#72' }))
  assert.deepEqual(view.errors, [])
  await view.unmount()
})
