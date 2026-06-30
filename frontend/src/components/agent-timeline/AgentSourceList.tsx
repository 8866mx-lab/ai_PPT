import React from 'react'
import type { ReadTimelineItem } from './AgentTimeline.types'
import styles from './AgentTimeline.module.css'

interface AgentSourceListProps {
  items: ReadTimelineItem[]
  intro?: string
}

const AgentSourceList: React.FC<AgentSourceListProps> = ({ items, intro }) => {
  if (!items.length) return null

  return (
    <div className={styles.readBlock}>
      {intro ? <p className={styles.readIntro}>{intro}</p> : null}
      {items.map((item) => (
        <div key={item.id} className={styles.pill}>
          <span className={styles.pillTag}>阅读</span>
          <span className={styles.pillText} title={item.url}>
            {item.title || item.url}
          </span>
          <a className={styles.pillLink} href={item.url} target="_blank" rel="noopener noreferrer">
            查看
          </a>
        </div>
      ))}
    </div>
  )
}

export default AgentSourceList
