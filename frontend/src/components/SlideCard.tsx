import React, { useState, useCallback } from 'react'
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter'
import { oneDark } from 'react-syntax-highlighter/dist/esm/styles/prism'
import type { SlideListItem } from '@/types'
import styles from './SlideCard.module.css'

interface SlideCardProps {
  slide: SlideListItem
  total: number
  defaultTab?: 'preview' | 'code'
  isRegenerating?: boolean
}

const SlideCard: React.FC<SlideCardProps> = ({
  slide,
  total,
  defaultTab = 'preview',
  isRegenerating = false,
}) => {
  const [activeTab, setActiveTab] = useState<'preview' | 'code'>(defaultTab)
  const [copied, setCopied] = useState(false)

  const handleCopy = useCallback(async () => {
    try {
      await navigator.clipboard.writeText(slide.html_code)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch {
      // ignore
    }
  }, [slide.html_code])

  return (
    <div className={`${styles.slideCard} ${isRegenerating ? styles.slideCardRegenerating : ''}`}>
      <div className={styles.slideCardHeader}>
        <div className={styles.slideCardTabs}>
          <button
            type="button"
            className={`${styles.slideTab} ${activeTab === 'preview' ? styles.slideTabActive : ''}`}
            onClick={() => setActiveTab('preview')}
          >
            预览
          </button>
          <button
            type="button"
            className={`${styles.slideTab} ${activeTab === 'code' ? styles.slideTabActive : ''}`}
            onClick={() => setActiveTab('code')}
          >
            代码
          </button>
        </div>
        <div className={styles.slideCardMeta}>
          <button type="button" className={styles.editLink}>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7" />
              <path d="M18.5 2.5a2.12 2.12 0 013 3L12 15l-4 1 1-4 9.5-9.5z" />
            </svg>
            高级编辑
          </button>
          <span>{slide.index}/{total}</span>
        </div>
      </div>
      {isRegenerating && (
        <div className={styles.regeneratingOverlay}>
          <span>重新生成中…</span>
        </div>
      )}
      <div className={styles.slideCardBody}>
        <div
          className={
            activeTab === 'preview' ? styles.slidePreviewPanel : styles.slidePreviewPanelHidden
          }
        >
          <div className={styles.slideCanvas}>
            <iframe
              className={styles.slideIframe}
              title={`幻灯片 ${slide.index}`}
              srcDoc={slide.html_code}
              sandbox="allow-same-origin allow-scripts"
            />
          </div>
        </div>
        <div
          className={`${styles.codeBlock} ${activeTab === 'code' ? styles.codeBlockVisible : ''}`}
        >
          <div className={styles.codeBlockToolbar}>
            <span>HTML</span>
            <button type="button" className={styles.btnCopy} onClick={() => void handleCopy()}>
              {copied ? '已复制' : '复制'}
            </button>
          </div>
          <SyntaxHighlighter
            language="html"
            style={oneDark}
            customStyle={{ margin: 0, background: 'transparent', flex: 1 }}
            className={styles.codeContent}
            showLineNumbers={false}
          >
            {slide.html_code}
          </SyntaxHighlighter>
        </div>
      </div>
    </div>
  )
}

export default SlideCard
