import React from 'react'
import type { PresentationTimelineItem } from './AgentTimeline.types'
import styles from './AgentTimeline.module.css'

interface AgentPresentationActionProps {
  item: PresentationTimelineItem
}

const AgentPresentationAction: React.FC<AgentPresentationActionProps> = ({ item }) => (
  <div className={styles.presentationRow}>
    <span className={styles.pillTag}>演示方式</span>
    <span>{item.detail}</span>
  </div>
)

export default AgentPresentationAction
