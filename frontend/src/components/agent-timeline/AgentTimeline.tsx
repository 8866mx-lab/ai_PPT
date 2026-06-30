import React, { useMemo } from 'react'
import AgentNarration from './AgentNarration'
import AgentPlanCard from './AgentPlanCard'
import AgentEventPill from './AgentEventPill'
import AgentSourceList from './AgentSourceList'
import AgentPresentationAction from './AgentPresentationAction'
import AgentVerifyIssue from './AgentVerifyIssue'
import { buildAgentTimeline } from './agentTimelineAdapter'
import type { AgentTimelineInput, ReadTimelineItem, TimelineItem } from './AgentTimeline.types'
import styles from './AgentTimeline.module.css'

interface AgentTimelineProps {
  input: AgentTimelineInput
  hideDuringClarify?: boolean
}

function groupReadItems(items: TimelineItem[]): Array<TimelineItem | { kind: 'read-group'; items: ReadTimelineItem[] }> {
  const result: Array<TimelineItem | { kind: 'read-group'; items: ReadTimelineItem[] }> = []
  let readBuffer: ReadTimelineItem[] = []

  const flushReads = () => {
    if (readBuffer.length) {
      result.push({ kind: 'read-group', items: [...readBuffer] })
      readBuffer = []
    }
  }

  for (const item of items) {
    if (item.kind === 'read') {
      readBuffer.push(item)
    } else {
      flushReads()
      result.push(item)
    }
  }
  flushReads()
  return result
}

const AgentTimeline: React.FC<AgentTimelineProps> = ({ input, hideDuringClarify }) => {
  const items = useMemo(() => buildAgentTimeline(input), [input])

  if (hideDuringClarify || items.length === 0) return null

  const grouped = groupReadItems(items)

  return (
    <div className={styles.timeline}>
      {grouped.map((entry, idx) => {
        if ('kind' in entry && entry.kind === 'read-group') {
          const groupKey = `read-group-${entry.items[0]?.id ?? idx}`
          return <AgentSourceList key={groupKey} items={entry.items} />
        }
        const item = entry as TimelineItem
        switch (item.kind) {
          case 'narration':
            return <AgentNarration key={item.id} item={item} />
          case 'plan':
            return <AgentPlanCard key={item.id} item={item} />
          case 'search':
          case 'summary':
            return <AgentEventPill key={item.id} item={item} />
          case 'presentation':
            return <AgentPresentationAction key={item.id} item={item} />
          case 'verify':
            return <AgentVerifyIssue key={item.id} item={item} />
          default:
            return null
        }
      })}
    </div>
  )
}

export default AgentTimeline
