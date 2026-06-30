import React, { useCallback, useEffect, useState } from 'react'
import type { TaskListItem } from '@/types'
import { useWorkspaceStore } from '@/stores/useWorkspaceStore'
import { slidesWithHtml } from '@/utils/previewPanel'
import SlideCard from './SlideCard'
import styles from './SlidePanel.module.css'

interface SlidePanelProps {
  task: TaskListItem | null
}

const SlidePanel: React.FC<SlidePanelProps> = ({ task }) => {
  const { slides, slideTotal } = useWorkspaceStore()
  const htmlSlides = slidesWithHtml(slides)

  const [presentOpen, setPresentOpen] = useState(false)
  const [presentIndex, setPresentIndex] = useState(0)

  const total = slideTotal || task?.page_count || htmlSlides.length
  const titleText = task?.title ? `${task.title} PPT` : 'AI PPT'
  const canPresent = htmlSlides.length > 0

  const closePresent = useCallback(() => setPresentOpen(false), [])

  const goPrev = useCallback(() => {
    setPresentIndex((i) => Math.max(0, i - 1))
  }, [])

  const goNext = useCallback(() => {
    setPresentIndex((i) => Math.min(htmlSlides.length - 1, i + 1))
  }, [htmlSlides.length])

  useEffect(() => {
    if (!presentOpen) return
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') closePresent()
      if (e.key === 'ArrowLeft') goPrev()
      if (e.key === 'ArrowRight') goNext()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [presentOpen, closePresent, goPrev, goNext])

  const openPresent = () => {
    if (!canPresent) return
    setPresentIndex(0)
    setPresentOpen(true)
  }

  const presentSlide = htmlSlides[presentIndex]

  if (!htmlSlides.length) {
    return null
  }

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
        {canPresent ? (
          <div className={styles.rightActions}>
            <button type="button" className={styles.rightActionBtn} onClick={openPresent}>
              放映
            </button>
          </div>
        ) : null}
      </div>

      <div className={styles.slidesScroll}>
        {htmlSlides.map((slide) => (
          <SlideCard key={slide.id} slide={slide} total={total} defaultTab="preview" />
        ))}
      </div>

      {presentOpen && presentSlide ? (
        <div className={styles.presentOverlay} role="dialog" aria-modal="true" aria-label="幻灯片放映">
          <div className={styles.presentToolbar}>
            <span>
              第 {presentIndex + 1} / {htmlSlides.length} 页 · {presentSlide.title}
            </span>
            <button type="button" className={styles.presentCloseBtn} onClick={closePresent}>
              退出放映 (Esc)
            </button>
          </div>
          <div className={styles.presentStage}>
            <iframe
              className={styles.presentIframe}
              title={`放映 第 ${presentSlide.index} 页`}
              srcDoc={presentSlide.html_code}
              sandbox="allow-same-origin allow-scripts"
            />
          </div>
          <div className={styles.presentNav}>
            <button
              type="button"
              className={styles.presentNavBtn}
              disabled={presentIndex <= 0}
              onClick={goPrev}
            >
              上一页
            </button>
            <button
              type="button"
              className={styles.presentNavBtn}
              disabled={presentIndex >= htmlSlides.length - 1}
              onClick={goNext}
            >
              下一页
            </button>
          </div>
        </div>
      ) : null}
    </section>
  )
}

export default SlidePanel
