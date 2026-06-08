import React, { useCallback, useEffect, useRef, useState } from 'react'
import { Tree, Button, Input, message } from 'antd'
import type { DataNode, TreeProps } from 'antd/es/tree'
import type { TaskListItem, TaskStatus, OutlinePage, EvidenceSource } from '@/types'
import { useWorkspaceStore } from '@/stores/useWorkspaceStore'
import { sendMessage } from '@/services/messageService'
import { uploadFile } from '@/services/fileService'
import { confirmOutline, updateOutline } from '@/services/outlineService'
import { regenerateSlide } from '@/services/slideService'
import { getMessages } from '@/services/messageService'
import styles from './TaskStream.module.css'

const GENERATING_STATUSES: TaskStatus[] = [
  'slide_planning',
  'asset_matching',
  'generating_html',
  'verifying',
  'regenerating',
]

const AGENT_STAGES: Array<{ status: TaskStatus; label: string }> = [
  { status: 'understanding', label: '理解' },
  { status: 'clarifying', label: '澄清' },
  { status: 'planning', label: '规划' },
  { status: 'collecting', label: '素材收集' },
  { status: 'summarizing', label: '证据归纳' },
  { status: 'outlining', label: '大纲' },
]

const POST_AGENT_STATUSES: TaskStatus[] = [
  ...GENERATING_STATUSES,
  'completed',
  'failed',
]

type StageState = 'pending' | 'running' | 'done'

function getStageState(stage: TaskStatus, current: TaskStatus): StageState {
  if (POST_AGENT_STATUSES.includes(current)) return 'done'
  if (current === 'created') return 'pending'

  const stages = AGENT_STAGES.map((s) => s.status)
  const stageIdx = stages.indexOf(stage)
  const currentStageIdx =
    current === 'awaiting_outline_confirm' ? stages.indexOf('outlining') : stages.indexOf(current)

  if (currentStageIdx < 0 || stageIdx < 0) return 'pending'
  if (stageIdx < currentStageIdx) return 'done'
  if (stageIdx === currentStageIdx) return 'running'
  return 'pending'
}

const OUTLINE_CONFIRMED_MSG = '大纲已确认，不可编辑'

function parseSlideIndexFromInstruction(text: string): number | null {
  const match = text.match(/第\s*(\d+)\s*页/)
  if (!match) return null
  const index = parseInt(match[1], 10)
  return Number.isFinite(index) && index > 0 ? index : null
}

function reorderOutlinePages(pages: OutlinePage[], treeData: DataNode[]): OutlinePage[] {
  return treeData.map((node, i) => {
    const orig = pages.find((p) => p.id === node.key)
    if (!orig) {
      return {
        id: String(node.key),
        index: i + 1,
        title: `第 ${i + 1} 页`,
        bullet_points: [],
        sort_order: i + 1,
      }
    }
    return { ...orig, index: i + 1, sort_order: i + 1 }
  })
}

interface TaskStreamProps {
  taskId: string | null
  task: TaskListItem | null
  onTaskUpdate: (task: TaskListItem) => void
  onRefreshTask: () => void
}

function outlineToTreeData(pages: OutlinePage[]): DataNode[] {
  return pages.map((p) => ({
    key: p.id,
    title: p.title,
  }))
}

function isSearchSkippedSource(source: EvidenceSource): boolean {
  return source.title === '联网检索已跳过' || source.title.includes('检索已跳过')
}

const TaskStream: React.FC<TaskStreamProps> = ({ taskId, task, onTaskUpdate, onRefreshTask }) => {
  const {
    messages,
    planSteps,
    evidence,
    outlinePages,
    uploadedFiles,
    currentSlideIndex,
    loading,
    loadWorkspace,
    taskDetail,
    streamMessage,
  } = useWorkspaceStore()

  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const [savingOutline, setSavingOutline] = useState(false)
  const [localPages, setLocalPages] = useState<OutlinePage[]>([])
  const [treeData, setTreeData] = useState<DataNode[]>([])
  const fileInputRef = useRef<HTMLInputElement>(null)
  const streamEndRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    setLocalPages(outlinePages)
    setTreeData(outlineToTreeData(outlinePages))
  }, [outlinePages])

  const isWorkflowActive =
    task != null && task.status !== 'created' && !['completed', 'failed'].includes(task.status)

  useEffect(() => {
    if (!isWorkflowActive) return
    streamEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, planSteps, evidence, outlinePages, streamMessage, isWorkflowActive])

  const isGenerating = task ? GENERATING_STATUSES.includes(task.status) : false
  const showConfirmBtn = task?.status === 'awaiting_outline_confirm'
  const showAgentStages = task != null && task.status !== 'created'

  const handleSend = useCallback(async () => {
    if (!taskId || !input.trim() || sending || isGenerating) return
    const content = input.trim()
    setSending(true)
    try {
      const res = await sendMessage(taskId, content)
      if (res.code === 200) {
        setInput('')
        const msgRes = await getMessages(taskId)
        if (msgRes.code === 200) {
          useWorkspaceStore.setState({ messages: msgRes.data.items })
        }
        if (task) {
          onTaskUpdate({ ...task, status: res.data.task_status, ui_step: res.data.ui_step })
        }
        onRefreshTask()

        const slideIndex = parseSlideIndexFromInstruction(content)
        if (task?.status === 'completed' && slideIndex != null) {
          const regRes = await regenerateSlide(taskId, slideIndex, content)
          if (regRes.code === 200) {
            useWorkspaceStore.setState({ currentSlideIndex: slideIndex })
            if (task) {
              onTaskUpdate({ ...task, status: 'regenerating', ui_step: 5 })
            }
          } else {
            message.error(regRes.message)
          }
        }

        void loadWorkspace(taskId)
      } else {
        message.error(res.message)
      }
    } catch {
      message.error('发送失败')
    } finally {
      setSending(false)
    }
  }, [taskId, input, sending, isGenerating, task, onTaskUpdate, onRefreshTask, loadWorkspace])

  const handleFileChange = useCallback(
    async (e: React.ChangeEvent<HTMLInputElement>) => {
      if (!taskId || !e.target.files?.length) return
      const file = e.target.files[0]
      try {
        const res = await uploadFile(taskId, file)
        if (res.code === 200) {
          void loadWorkspace(taskId)
        } else {
          message.error(res.message)
        }
      } catch {
        message.error('上传失败')
      }
      e.target.value = ''
    },
    [taskId, loadWorkspace]
  )

  const handleConfirmOutline = useCallback(async () => {
    if (!taskId || confirming) return
    setConfirming(true)
    try {
      const res = await confirmOutline(taskId)
      if (res.code === 200) {
        if (task) {
          onTaskUpdate({
            ...task,
            status: 'slide_planning',
            ui_step: 5,
          })
        }
        onRefreshTask()
        void loadWorkspace(taskId)
      } else {
        message.error(res.message)
      }
    } catch {
      message.error('确认失败')
    } finally {
      setConfirming(false)
    }
  }, [taskId, confirming, task, onTaskUpdate, onRefreshTask, loadWorkspace])

  const persistOutline = useCallback(
    async (pages: OutlinePage[]): Promise<boolean> => {
      if (!taskId) return false
      const res = await updateOutline(taskId, pages)
      if (res.code === 409) {
        message.warning(res.message || OUTLINE_CONFIRMED_MSG)
        return false
      }
      if (res.code !== 200) {
        message.error(res.message)
        return false
      }
      void loadWorkspace(taskId)
      return true
    },
    [taskId, loadWorkspace]
  )

  const handleTitleChange = useCallback((pageId: string, title: string) => {
    setLocalPages((prev) => prev.map((p) => (p.id === pageId ? { ...p, title } : p)))
  }, [])

  const handleSaveOutline = useCallback(async () => {
    if (!taskId || savingOutline) return
    setSavingOutline(true)
    try {
      await persistOutline(localPages)
    } finally {
      setSavingOutline(false)
    }
  }, [taskId, savingOutline, localPages, persistOutline])

  const handleOutlineEditBlocked = useCallback(() => {
    message.warning(OUTLINE_CONFIRMED_MSG)
  }, [])

  const handleTreeDrop: TreeProps['onDrop'] = async (info) => {
    const dropKey = info.node.key
    const dragKey = info.dragNode.key
    const data = [...treeData]
    const dragIndex = data.findIndex((d) => d.key === dragKey)
    const dropIndex = data.findIndex((d) => d.key === dropKey)
    if (dragIndex < 0 || dropIndex < 0) return
    const [item] = data.splice(dragIndex, 1)
    data.splice(dropIndex, 0, item)
    setTreeData(data)
    const pages = reorderOutlinePages(localPages, data)
    setLocalPages(pages)
    if (taskId) {
      await persistOutline(pages)
    }
  }

  const handleAddPage = useCallback(async () => {
    if (!taskId) return
    const newPage: OutlinePage = {
      id: `outline-new-${Date.now()}`,
      index: localPages.length + 1,
      title: `新页面 ${localPages.length + 1}`,
      bullet_points: [],
      sort_order: localPages.length + 1,
    }
    const pages = [...localPages, newPage]
    setLocalPages(pages)
    setTreeData(outlineToTreeData(pages))
    await persistOutline(pages)
  }, [taskId, localPages, persistOutline])

  const handleRemovePage = useCallback(
    async (pageId: string) => {
      if (!taskId || localPages.length <= 1) return
      const pages = localPages.filter((p) => p.id !== pageId)
      setLocalPages(pages)
      setTreeData(outlineToTreeData(pages))
      await persistOutline(pages)
    },
    [taskId, localPages, persistOutline]
  )

  const renderOutlinePageRow = (page: OutlinePage, editable: boolean) => (
    <div>
      <div className={styles.outlineRowMain}>
        <span className={styles.outlineNum}>{page.index}</span>
        {editable ? (
          <Input
            value={page.title}
            size="small"
            style={{ flex: 1 }}
            onChange={(e) => handleTitleChange(page.id, e.target.value)}
            onClick={(e) => e.stopPropagation()}
          />
        ) : (
          <span
            className={styles.outlineTitleReadonly}
            onClick={(e) => {
              e.stopPropagation()
              handleOutlineEditBlocked()
            }}
          >
            {page.title}
          </span>
        )}
      </div>
      {page.bullet_points.length > 0 && (
        <ul className={styles.outlineBullets}>
          {page.bullet_points.map((bp, i) => (
            <li key={i}>{bp}</li>
          ))}
        </ul>
      )}
    </div>
  )

  const getPlaceholder = () => {
    if (isGenerating) return '生成中，请稍候…'
    if (task?.status === 'awaiting_outline_confirm')
      return '可在此修改大纲要求，如「第 6 页改为国内框架对比」'
    if (task?.status === 'completed')
      return '描述一下需要在幻灯片中修改、添加或改进的内容…'
    return '描述你的 PPT 主题、受众和页数要求…'
  }

  const renderStageStatusBadge = (state: StageState) => (
    <span className={styles.stageStatus}>
      <span
        className={`${styles.checkDot} ${
          state === 'done'
            ? styles.checkDotDone
            : state === 'running'
              ? styles.checkDotRunning
              : ''
        }`}
      />
      {state === 'done' ? '已完成' : state === 'running' ? '进行中' : '等待中'}
    </span>
  )

  const renderStageCardContent = (stage: TaskStatus, state: StageState) => {
    if (!task) return null

    if (stage === 'understanding') {
      const sceneLabel =
        task.scene_type === 'course_lecture'
          ? '课程讲义'
          : task.scene_type === 'work_report'
            ? '工作汇报'
            : '通用'
      return (
        <p>
          场景识别：<strong>{sceneLabel}</strong>
          {taskDetail?.audience ? ` · 受众：${taskDetail.audience}` : ''}
          {task.page_count ? ` · 建议页数：${task.page_count} 页` : ''}
          {taskDetail?.style ? ` · 风格：${taskDetail.style}` : ''}
        </p>
      )
    }

    if (stage === 'clarifying') {
      return <p>{streamMessage || (state === 'done' ? '需求细节已澄清' : '正在澄清需求细节…')}</p>
    }

    if (stage === 'planning') {
      if (planSteps.length === 0) {
        return <p>{streamMessage || '正在规划任务步骤…'}</p>
      }
      return (
        <ul className={styles.checklist}>
          {planSteps.map((step) => (
            <li key={step.id}>
              <span
                className={`${styles.checkDot} ${
                  step.status === 'done'
                    ? styles.checkDotDone
                    : step.status === 'running'
                      ? styles.checkDotRunning
                      : ''
                }`}
              />
              {step.name}
            </li>
          ))}
        </ul>
      )
    }

    if (stage === 'collecting') {
      return <p>{streamMessage || (state === 'done' ? '素材收集完成' : '正在联网检索素材…')}</p>
    }

    if (stage === 'summarizing') {
      if (evidence && (evidence.summary_points.length > 0 || evidence.sources.length > 0)) {
        const searchSkipped = evidence.sources.some(isSearchSkippedSource)
        const displaySources = evidence.sources.filter((s) => !isSearchSkippedSource(s))
        return (
          <>
            {searchSkipped && <p className={styles.skipNotice}>跳过联网检索</p>}
            {evidence.summary_points.length > 0 && (
              <ul>
                {evidence.summary_points.map((pt, i) => (
                  <li key={i}>
                    {pt.text}
                    {pt.source ? `（来源：${pt.source}）` : ''}
                  </li>
                ))}
              </ul>
            )}
            {displaySources.length > 0 && (
              <ul className={styles.sourceList}>
                {displaySources.map((src) => (
                  <li key={src.id}>
                    {src.source_url ? (
                      <a href={src.source_url} target="_blank" rel="noopener noreferrer">
                        {src.title}
                      </a>
                    ) : (
                      src.title
                    )}
                    {src.summary ? `：${src.summary}` : ''}
                  </li>
                ))}
              </ul>
            )}
          </>
        )
      }
      return <p>{streamMessage || '正在归纳证据要点…'}</p>
    }

    if (stage === 'outlining') {
      if (outlinePages.length === 0) {
        return <p>{streamMessage || '正在生成大纲…'}</p>
      }
      return (
        <>
          <div className={styles.outlineTreeWrap}>
            <Tree
              draggable={showConfirmBtn}
              blockNode
              treeData={treeData}
              onDrop={showConfirmBtn ? handleTreeDrop : undefined}
              titleRender={(node) => {
                const page = localPages.find((p) => p.id === node.key)
                if (!page) return null
                return (
                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'flex-start',
                      justifyContent: 'space-between',
                      width: '100%',
                    }}
                  >
                    {renderOutlinePageRow(page, showConfirmBtn)}
                    {showConfirmBtn && (
                      <Button
                        type="text"
                        size="small"
                        danger
                        onClick={(e) => {
                          e.stopPropagation()
                          void handleRemovePage(String(node.key))
                        }}
                      >
                        删除
                      </Button>
                    )}
                  </div>
                )
              }}
            />
          </div>
          {showConfirmBtn && (
            <>
              <Button type="link" onClick={() => void handleAddPage()} style={{ padding: 0, marginTop: 8 }}>
                + 添加页面
              </Button>
              <Button
                className={styles.saveOutlineBtn}
                loading={savingOutline}
                onClick={() => void handleSaveOutline()}
              >
                保存修改
              </Button>
              <Button
                type="primary"
                className={styles.confirmBtn}
                loading={confirming}
                onClick={() => void handleConfirmOutline()}
              >
                确认大纲，开始生成
              </Button>
            </>
          )}
        </>
      )
    }

    return null
  }

  const renderAgentStageCards = () => {
    if (!showAgentStages || !task) return null

    return AGENT_STAGES.map(({ status, label }) => {
      const state = getStageState(status, task.status)
      if (state === 'pending') return null

      const isOutlineActive = status === 'outlining' && task.status === 'awaiting_outline_confirm'

      return (
        <div
          key={status}
          className={`${styles.card} ${state === 'running' || isOutlineActive ? styles.cardActive : ''}`}
        >
          <div className={styles.cardHeader}>
            <div className={styles.cardLabel}>
              {status === 'outlining' && isOutlineActive ? '大纲 · 待确认' : label}
            </div>
            {renderStageStatusBadge(state)}
          </div>
          {renderStageCardContent(status, state)}
        </div>
      )
    })
  }

  const renderGeneratingCard = () => {
    if (!task) return null

    if (task.status === 'completed') {
      return (
        <div className={styles.card}>
          <div className={styles.cardHeader}>
            <div className={styles.cardLabel}>逐页生成</div>
            {renderStageStatusBadge('done')}
          </div>
          <p>{task.page_count} 页幻灯片已全部生成并通过 Verifier 校验。</p>
        </div>
      )
    }

    if (!isGenerating) return null

    const total = task.page_count
    const current = currentSlideIndex ?? 1
    const progress = Math.round(((current - 1) / total) * 100 + 30)
    return (
      <div className={`${styles.card} ${styles.cardActive}`}>
        <div className={styles.cardHeader}>
          <div className={styles.cardLabel}>逐页生成 · 第 {current} / {total} 页</div>
          {renderStageStatusBadge('running')}
        </div>
        <p><strong>{outlinePages[current - 1]?.title ?? `第 ${current} 页`}</strong></p>
        <ul className={styles.checklist} style={{ marginTop: 8 }}>
          <li><span className={`${styles.checkDot} ${styles.checkDotDone}`} />Slide Planner 拆解完成</li>
          <li><span className={`${styles.checkDot} ${styles.checkDotDone}`} />配图生成完成</li>
          <li><span className={`${styles.checkDot} ${styles.checkDotRunning}`} />HTML 代码生成中…</li>
          <li><span className={styles.checkDot} />Verifier 校验</li>
        </ul>
        <div className={styles.progressBar}>
          <div className={styles.progressFill} style={{ width: `${Math.min(progress, 95)}%` }} />
        </div>
        <p style={{ fontSize: 12, color: 'var(--color-text-secondary)', marginTop: 8 }}>
          已完成 {Math.max(0, current - 1)} 页 · 当前第 {current} 页
        </p>
      </div>
    )
  }

  const renderOutlineConfirmedCard = () => {
    if (!isGenerating && task?.status !== 'completed') return null
    const confirmedMsg = messages.find((m) => m.role === 'assistant' && m.content.includes('确认'))
    if (!confirmedMsg || task?.status === 'completed') return null
    return (
      <div className={styles.card}>
        <div className={styles.cardLabel}>大纲已确认</div>
        <p>{confirmedMsg.content}</p>
      </div>
    )
  }

  if (!taskId) {
    return (
      <section className={styles.stream}>
        <div className={styles.streamEmpty}>等待输入…</div>
      </section>
    )
  }

  return (
    <div className={styles.streamColumn}>
      <div className={styles.stream}>
        {loading && messages.length === 0 ? (
          <div className={styles.streamEmpty}>加载中…</div>
        ) : messages.length === 0 && task?.status === 'created' ? (
          <div className={styles.streamEmpty}>等待输入…</div>
        ) : null}

        {messages.map((msg) =>
          msg.role === 'user' ? (
            <div key={msg.id} className={styles.bubbleUser}>{msg.content}</div>
          ) : (
            <div key={msg.id} className={styles.bubbleAssistant}>{msg.content}</div>
          )
        )}

        {renderAgentStageCards()}

        {renderOutlineConfirmedCard()}
        {renderGeneratingCard()}
        <div ref={streamEndRef} />
      </div>

      {uploadedFiles.length > 0 && (
        <div className={styles.fileTags}>
          {uploadedFiles.map((f) => (
            <span key={f.id} className={styles.fileTag}>
              {f.filename}
            </span>
          ))}
        </div>
      )}

      <div className={styles.inputArea}>
        <div className={styles.inputWrap}>
          <button
            className={styles.iconBtn}
            title="上传附件"
            aria-label="上传附件"
            onClick={() => fileInputRef.current?.click()}
            disabled={isGenerating}
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M21.44 11.05l-9.19 9.19a6 6 0 01-8.49-8.49l9.19-9.19a4 4 0 015.66 5.66l-9.2 9.19a2 2 0 01-2.83-2.83l8.49-8.48" />
            </svg>
          </button>
          <input
            ref={fileInputRef}
            type="file"
            className={styles.hiddenInput}
            accept=".pdf,.docx,.txt,image/*"
            onChange={(e) => void handleFileChange(e)}
          />
          <textarea
            rows={1}
            placeholder={getPlaceholder()}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={isGenerating}
            style={isGenerating ? { opacity: 0.6 } : undefined}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault()
                void handleSend()
              }
            }}
          />
          <button
            className={styles.sendBtn}
            title="发送"
            aria-label="发送"
            disabled={isGenerating || sending || !input.trim()}
            onClick={() => void handleSend()}
            style={isGenerating ? { opacity: 0.5 } : undefined}
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M22 2L11 13M22 2l-7 20-4-9-9-4 20-7z" />
            </svg>
          </button>
        </div>
      </div>
    </div>
  )
}

export default TaskStream
