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
