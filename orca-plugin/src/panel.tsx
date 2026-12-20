import { atom, Box, Code, EmptyState, Heading, Link, plugin, read, RelativeTime, Row, set, Stack, Text, Badge, type PanelContext } from 'orca'
import type { Waiting } from './protocol'
import { ticketUrl } from './waiting'

const items = atom<Waiting[]>([])

export function setup(ctx: PanelContext): void {
  ctx.subscriptions.push(plugin.on('waiting.changed', (p) => set(items, p.items)))
  void plugin.request('waiting.get').then((a) => set(items, a.items))
}

export default function Panel() {
  const list = read(items)
  return (
    <Stack gap="md">
      <Row justify="between">
        <Heading level={2}>Waiting</Heading>
        <Badge tone={list.length ? 'warning' : 'neutral'}>{String(list.length)}</Badge>
      </Row>
      {list.length === 0 ? (
        <EmptyState title="Nothing waiting" description="No owner step is open." icon="check" />
      ) : (
        list.map((i) => {
          const url = ticketUrl(i.ref)
          return (
            <Box key={i.ref} direction="column" gap="xs" padding="sm" border radius="md">
              {url ? <Link href={url}>{i.ref}</Link> : <Text>{i.ref}</Text>}
              <Text weight="medium">{i.step}</Text>
              <Text muted size="xs">
                Takes {i.how_long || '?'}
                {i.listed_at ? ' · waiting ' : ''}
                {i.listed_at ? <RelativeTime at={Date.parse(i.listed_at)} format="duration" /> : null}
              </Text>
              <Row gap="xs" align="center">
                <Text muted size="xs">Reply</Text>
                <Code>{i.reply}</Code>
              </Row>
            </Box>
          )
        })
      )}
    </Stack>
  )
}
