import React from 'react'
import type { VerifyTimelineItem } from './AgentTimeline.types'
import styles from './AgentTimeline.module.css'

interface AgentVerifyIssueProps {
  item: VerifyTimelineItem
}

const AgentVerifyIssue: React.FC<AgentVerifyIssueProps> = ({ item }) => (
  <div className={styles.verifyRow}>
    <strong>校验</strong> {item.text}
  </div>
)

export default AgentVerifyIssue
