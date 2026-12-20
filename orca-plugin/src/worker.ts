// Reads waiting.json (the worker is a plain Node process, so node:fs works) and drives the status bar.
import type { OrcaWorkerApi } from 'orca/worker'
import { readFileSync, watch, type FSWatcher } from 'node:fs'
import { homedir } from 'node:os'
import { join } from 'node:path'
import type { Waiting } from './protocol'
import { barText, newItems, parseWaiting } from './waiting'

const dir = (): string => process.env.CREW_WRANGLER_DIR || join(homedir(), '.caos', 'wrangler')

let stop = (): void => {}

export default function activate(orca: OrcaWorkerApi): void {
  let items: Waiting[] = []
  let loaded = false
  let last = ''

  async function bar(): Promise<void> {
    await orca.host.call('statusBar.update', {
      id: 'waiting',
      text: barText(items.length),
      tone: items.length ? 'warning' : 'neutral',
      visible: true
    })
  }

  function load(): void {
    let text = ''
    try {
      text = readFileSync(join(dir(), 'waiting.json'), 'utf8')
    } catch {
      text = '[]'
    }
    if (text === last) return
    const next = parseWaiting(text)
    if (!next) return
    last = text
    const added = newItems(loaded ? items : null, next)
    loaded = true
    items = next
    for (const i of added) void orca.host.call('notifications.show', { title: i.ref, body: i.step }).catch(() => {})
    orca.panels.post('waiting.changed', { items })
    void bar()
  }

  orca.panels.handle('waiting.get', async () => ({ items }))

  const focus = async (): Promise<string> => {
    const { workspaces } = await orca.host.call('workspace.list')
    const root = dir()
    const ws = workspaces.find((w) => w.path === root) ?? workspaces.find((w) => w.name.startsWith('WRANGLER'))
    if (!ws) return 'no WRANGLER workspace'
    const { terminals } = await orca.host.call('terminal.list', { workspaceId: ws.id })
    const t = terminals.find((x) => x.title === 'wrangler') ?? terminals[0]
    if (!t) return 'no wrangler terminal'
    const r = await orca.host.call('terminal.focus', { terminalId: t.id })
    return r.focused ? `focused ${t.id}` : `not focused ${t.id}`
  }
  orca.commands.register('wrangler.focus', focus)
  orca.panels.handle('wrangler.focus', async () => ({ result: await focus() }))

  load()
  void bar()
  let watcher: FSWatcher | undefined
  let debounce: ReturnType<typeof setTimeout> | undefined
  try {
    watcher = watch(dir(), () => {
      clearTimeout(debounce)
      debounce = setTimeout(load, 100)
    })
    watcher.on('error', () => {})
  } catch {}
  // A re-post heals a panel that opened while the worker was restarting.
  const poll = setInterval(() => {
    load()
    orca.panels.post('waiting.changed', { items })
  }, 5000)

  stop = () => {
    clearInterval(poll)
    clearTimeout(debounce)
    watcher?.close()
  }
}

export function deactivate(): void {
  stop()
}
