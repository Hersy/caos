import type { Waiting } from './protocol'

export function parseWaiting(text: string): Waiting[] | null {
  let data: unknown
  try {
    data = JSON.parse(text)
  } catch {
    return null
  }
  if (!Array.isArray(data)) return null
  return data.flatMap((i): Waiting[] => {
    if (!i || typeof i !== 'object' || typeof i.ref !== 'string') return []
    const s = (v: unknown): string => (typeof v === 'string' ? v : '')
    return [{ ref: i.ref, step: s(i.step), how_long: s(i.how_long), reply: s(i.reply), listed_at: s(i.listed_at) }]
  })
}

export function ticketUrl(ref: string): string | undefined {
  const m = /^([\w.-]+)\/([\w.-]+)#(\d+)$/.exec(ref)
  return m ? `https://github.com/${m[1]}/${m[2]}/issues/${m[3]}` : undefined
}

export function barText(n: number): string {
  return `⚑ ${n}`
}

export function newItems(prev: Waiting[] | null, next: Waiting[]): Waiting[] {
  if (!prev) return []
  const seen = new Set(prev.map((i) => i.ref))
  return next.filter((i) => !seen.has(i.ref))
}
