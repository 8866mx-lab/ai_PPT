import React from 'react'
import type { PlanTimelineItem } from './AgentTimeline.types'
import styles from './AgentTimeline.module.css'

interface AgentPlanCardProps {
  item: PlanTimelineItem
}

function stepIcon(status: string): string {
  if (status === 'completed') return '✓'
  if (status === 'running') return '◉'
  if (status === 'failed') return '✕'
  return '○'
}

function stepClass(status: string): string {
  if (status === 'completed') return styles.planStepDone
  if (status === 'running') return styles.planStepRunning
  if (status === 'failed') return styles.planStepFailed
  return ''
}

const AgentPlanCard: React.FC<AgentPlanCardProps> = ({ item }) => {
  const { plan } = item
  const remaining = plan.steps.filter((s) => s.status !== 'completed').length

  return (
    <section className={styles.planCard}>
      <div className={styles.planTitle}>{plan.title}</div>
      <div className={styles.planMeta}>
        {remaining > 0 ? `还剩 ${remaining} 项任务` : '全部任务已完成'}
      </div>
      <ul className={styles.planList}>
        {plan.steps.map((step) => (
          <li key={step.stepId} className={`${styles.planStep} ${stepClass(step.status)}`}>
            <span className={styles.stepIcon}>{stepIcon(step.status)}</span>
            <span>{step.name}</span>
          </li>
        ))}
      </ul>
    </section>
  )
}

export default AgentPlanCard
