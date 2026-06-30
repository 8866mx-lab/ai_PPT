import React, { useEffect, useState } from 'react'
import type { ClarificationTraceEvent } from '@/types'
import styles from './ClarificationTraceList.module.css'

interface ClarificationTraceListProps {
  events: ClarificationTraceEvent[]
  /** 表单已就绪时默认收起思考过程 */
  formReady?: boolean
  elapsedMs?: number
}

function formatElapsed(ms: number): string {
  if (ms < 1000) return `${Math.max(1, Math.round(ms / 100) * 100)}ms`
  return `${Math.round(ms / 1000)}s`
}

const ClarificationTraceList: React.FC<ClarificationTraceListProps> = ({
  events,
  formReady = false,
  elapsedMs,
}) => {
  const [expanded, setExpanded] = useState(!formReady)
  const visibleEvents = events.filter((e) => e.status !== 'pending')
  const doneCount = visibleEvents.filter((e) => e.status === 'done').length
  const headline = visibleEvents[0]?.title ?? '理解你的需求'

  useEffect(() => {
    if (formReady) setExpanded(false)
  }, [formReady])

  if (!visibleEvents.length) return null

  const elapsedLabel =
    elapsedMs != null && elapsedMs > 0
      ? `已完成 ${formatElapsed(elapsedMs)}`
      : doneCount > 0
        ? `已完成 ${doneCount} 步`
        : '处理中'

  return (
    <section className={styles.wrap}>
      <button
        type="button"
        className={styles.collapseBar}
        onClick={() => setExpanded((v) => !v)}
        aria-expanded={expanded}
      >
        <span className={styles.collapseMeta}>{elapsedLabel}</span>
        <span className={styles.chevron}>{expanded ? '▴' : '▾'}</span>
      </button>

      {expanded ? (
        <div className={styles.narrative}>
          <button
            type="button"
            className={styles.sectionHead}
            onClick={() => setExpanded(false)}
          >
            <span className={styles.bulb} aria-hidden>
              💡
            </span>
            <span className={styles.sectionTitle}>{headline}</span>
            <span className={styles.chevron}>▴</span>
          </button>

          {visibleEvents.map((event) => (
            <article key={`${event.title}-${event.detail}`} className={styles.passage}>
              <h4 className={styles.passageTitle}>{event.title}</h4>
              <p className={styles.passageBody}>{event.detail}</p>
            </article>
          ))}
        </div>
      ) : null}
    </section>
  )
}

export default ClarificationTraceList
