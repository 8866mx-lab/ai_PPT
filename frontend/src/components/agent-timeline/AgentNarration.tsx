import React from 'react'
import type { NarrationTimelineItem } from './AgentTimeline.types'
import styles from './AgentTimeline.module.css'

interface AgentNarrationProps {
  item: NarrationTimelineItem
}

const AgentNarration: React.FC<AgentNarrationProps> = ({ item }) => (
  <div className={styles.narration}>{item.text}</div>
)

export default AgentNarration
