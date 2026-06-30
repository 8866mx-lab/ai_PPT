import React from 'react'
import type { SearchTimelineItem, SummaryTimelineItem } from './AgentTimeline.types'
import styles from './AgentTimeline.module.css'

interface AgentEventPillProps {
  item: SearchTimelineItem | SummaryTimelineItem
}

const AgentEventPill: React.FC<AgentEventPillProps> = ({ item }) => {
  if (item.kind === 'search') {
    return (
      <div className={styles.pill}>
        <span className={styles.pillTag}>搜索</span>
        <span className={styles.pillText}>{item.query}</span>
        {item.url ? (
          <a className={styles.pillLink} href={item.url} target="_blank" rel="noopener noreferrer">
            查看
          </a>
        ) : null}
      </div>
    )
  }

  return (
    <div className={styles.summaryRow}>
      <span className={styles.pillTag}>思考</span>
      <span>{item.text}</span>
      {item.viewRef ? (
        <a className={styles.pillLink} href={item.viewRef} target="_blank" rel="noopener noreferrer">
          查看
        </a>
      ) : null}
    </div>
  )
}

export default AgentEventPill
