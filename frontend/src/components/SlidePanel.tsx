import React from 'react'
import type { TaskListItem } from '@/types'
import { useWorkspaceStore } from '@/stores/useWorkspaceStore'
import SlideCard from './SlideCard'
import styles from './SlidePanel.module.css'

interface SlidePanelProps {
  task: TaskListItem | null
}

const GENERATING_STATUSES = [
  'slide_planning',
  'asset_matching',
  'generating_html',
  'verifying',
  'regenerating',
]

const SlidePanel: React.FC<SlidePanelProps> = ({ task }) => {
  const { slides, slideTotal, currentSlideIndex } = useWorkspaceStore()

  const isGenerating = task ? GENERATING_STATUSES.includes(task.status) : false
  const isAwaitingOutline = task?.status === 'awaiting_outline_confirm' || task?.status === 'outlining'
  const total = slideTotal || task?.page_count || slides.length || 0

  const sceneLabel =
    task?.scene_type === 'course_lecture'
      ? '课程讲义'
      : task?.scene_type === 'work_report'
        ? '工作汇报'
        : ''

  const titleText = task
    ? sceneLabel
      ? `${task.title} · ${sceneLabel}`
      : `${task.title} PPT`
    : 'AI PPT'

  const canPresent = slides.length > 0
  const regeneratingIndex = task?.status === 'regenerating' ? currentSlideIndex : null

  return (
    <section className={styles.right}>
      <div className={styles.rightHeader}>
        <div className={styles.rightTitle}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z" />
            <path d="M14 2v6h6" />
          </svg>
          {titleText}
        </div>
        <div className={styles.rightActions}>
          <button className={`${styles.rightActionBtn} ${styles.disabled}`} title="即将推出">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <circle cx="18" cy="5" r="3" />
              <circle cx="6" cy="12" r="3" />
              <circle cx="18" cy="19" r="3" />
            </svg>
            分享
          </button>
          <button
            className={`${styles.rightActionBtn} ${!canPresent ? styles.disabled : ''}`}
            title="放映预览"
            disabled={!canPresent}
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <polygon points="5 3 19 12 5 21 5 3" />
            </svg>
            放映
          </button>
          <button className={`${styles.rightActionBtn} ${styles.disabled}`} title="即将推出">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4M7 10l5 5 5-5M12 15V3" />
            </svg>
            下载
          </button>
        </div>
      </div>

      {slides.length > 0 ? (
        <div className={styles.slidesScroll}>
          {slides.map((slide, idx) => (
            <SlideCard
              key={slide.id}
              slide={slide}
              total={total}
              defaultTab={idx === 1 ? 'code' : 'preview'}
              isRegenerating={regeneratingIndex === slide.index}
            />
          ))}
        </div>
      ) : isAwaitingOutline ? (
        <div className={styles.slidesEmpty}>
          <p style={{ color: 'var(--color-text-secondary)' }}>大纲确认后将开始逐页生成</p>
          <p style={{ fontSize: 13, color: 'var(--color-text-muted)' }}>
            共 {task?.page_count ?? 0} 页 · 等待确认 · 生成后逐页卡片展示
          </p>
        </div>
      ) : isGenerating ? (
        <div className={styles.slidesEmpty}>
          <p style={{ color: 'var(--color-text-secondary)' }}>正在逐页生成幻灯片…</p>
          <p style={{ fontSize: 13, color: 'var(--color-text-muted)' }}>
            已完成 {slides.length} / {total} 页
          </p>
        </div>
      ) : (
        <div className={styles.slidesEmpty}>
          <svg
            width="48"
            height="48"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
            style={{ opacity: 0.4 }}
          >
            <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z" />
            <path d="M14 2v6h6" />
          </svg>
          <p>等待生成…</p>
          <p style={{ fontSize: 12 }}>生成后将在此逐页展示预览与 HTML 代码</p>
        </div>
      )}
    </section>
  )
}

export default SlidePanel
