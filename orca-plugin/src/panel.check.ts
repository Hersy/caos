import { defineCheck } from 'orca/testing'

const now = Date.now()
const mk = (n: number, ago: number) => ({
  ref: `acme/app#${70 + n}`,
  step: `Sign in to dashboard ${n}`,
  how_long: `${n} min`,
  reply: `done ${n}`,
  listed_at: new Date(now - ago).toISOString()
})
const items = (...x: ReturnType<typeof mk>[]) => ({ requests: { 'waiting.get': () => ({ items: x }) } })

export default defineCheck({
  empty: items(),
  one: items(mk(1, 60_000)),
  three: items(mk(1, 60_000), mk(2, 5 * 60_000), mk(3, 20 * 60_000)),
  no_owner: items({ ...mk(1, 60_000), ref: 'app#71' }),
  over_an_hour: items(mk(1, 3 * 3_600_000 + 10 * 60_000))
})
