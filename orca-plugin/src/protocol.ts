export {}

/** One line of ~/.caos/wrangler/waiting.json, as the wrangler writes it. */
export type Waiting = {
  ref: string
  step: string
  how_long: string
  reply: string
  listed_at: string
}

declare module 'orca' {
  interface PluginRequests {
    'wrangler.focus': { output: { result: string } }
    'waiting.get': { output: { items: Waiting[] } }
  }
  interface PluginPanelEvents {
    'waiting.changed': { items: Waiting[] }
  }
}
