import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Tree, Button, Input, message } from 'antd'
import type { DataNode, TreeProps } from 'antd/es/tree'
import type { TaskListItem, OutlinePage } from '@/types'
import { parseTaskStage } from '@/types'
import { useWorkspaceStore } from '@/stores/useWorkspaceStore'
import { sendMessage } from '@/services/messageService'
import { uploadFile } from '@/services/fileService'
import { updateOutline, confirmOutline } from '@/services/outlineService'
import { regenerateSlide } from '@/services/slideService'
import { getMessages } from '@/services/messageService'
import { pauseTask, resumeTask } from '@/services/workflowService'
import ConfirmationCard from './ConfirmationCard'
import ClarificationHistory from './ClarificationHistory'
import ClarificationTraceList from './ClarificationTraceList'
import AgentTimeline from './agent-timeline/AgentTimeline'
import type { AgentTimelineInput } from './agent-timeline/AgentTimeline.types'
import {
  confirmationKindFromSnapshot,
  isGeneratingStage,
  isTaskRunningStage,
  shouldShowClarificationHistory,
  shouldShowFailureControlCard,
  shouldShowGateControlCard,
} from '@/utils/stageMapping'
import { isGuideModeStage } from '@/utils/previewPanel'
import {
  canRegenerateSlideFromChat,
  inputPlaceholderForStage,
  shouldStickStreamToBottom,
} from '@/utils/agentStageCards'
import { isNearStreamBottom, scrollStreamToBottom } from '@/utils/streamScroll'
import styles from './TaskStream.module.css'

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

const TaskStream: React.FC<TaskStreamProps> = ({ taskId, task, onTaskUpdate, onRefreshTask }) => {
  const {
    messages,
    planSteps,
    evidence,
    outlinePages,
    uploadedFiles,
    loading,
    loadWorkspace,
    taskDetail,
    streamMessage,
    snapshot,
    pageStatuses,
    submittingAction,
    clarifyTraceStream,
    clarifyTraceElapsedMs,
    clarifyError,
    clearClarifyError,
    workflowEvents,
    slides,
    refreshWorkflowArtifacts,
    workspaceLoadError,
    setSubmittingAction,
  } = useWorkspaceStore()

  const currentStage = snapshot?.current_stage ?? task?.current_stage ?? 'INIT'
  const parsedCurrentStage = parseTaskStage(currentStage)
  const confirmationKind = confirmationKindFromSnapshot(snapshot)

  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [pauseBusy, setPauseBusy] = useState(false)
  const [savingOutline, setSavingOutline] = useState(false)
  const [localPages, setLocalPages] = useState<OutlinePage[]>([])
  const [treeData, setTreeData] = useState<DataNode[]>([])
  const fileInputRef = useRef<HTMLInputElement>(null)
  const streamRef = useRef<HTMLDivElement>(null)
  const stickToBottomRef = useRef(true)
  const programmaticScrollRef = useRef(false)
  const outlineFetchKeyRef = useRef<string | null>(null)
  const lastScrollHeightRef = useRef(0)

  useEffect(() => {
    setLocalPages(outlinePages)
    setTreeData(outlineToTreeData(outlinePages))
  }, [outlinePages])

  const autoScrollEnabled = shouldStickStreamToBottom(currentStage, confirmationKind)

  useEffect(() => {
    stickToBottomRef.current = true
    lastScrollHeightRef.current = 0
  }, [taskId])

  useEffect(() => {
    const el = streamRef.current
    if (!el) return
    const onScroll = () => {
      if (programmaticScrollRef.current) return
      stickToBottomRef.current = isNearStreamBottom(el)
    }
    const onWheel = (e: WheelEvent) => {
      if (e.deltaY < 0) stickToBottomRef.current = false
    }
    el.addEventListener('scroll', onScroll, { passive: true })
    el.addEventListener('wheel', onWheel, { passive: true })
    return () => {
      el.removeEventListener('scroll', onScroll)
      el.removeEventListener('wheel', onWheel)
    }
  }, [taskId])

  useEffect(() => {
    if (!autoScrollEnabled) return
    const el = streamRef.current
    if (!el || !stickToBottomRef.current) return

    if (el.scrollHeight > lastScrollHeightRef.current || lastScrollHeightRef.current === 0) {
      scrollStreamToBottom(el, programmaticScrollRef)
      lastScrollHeightRef.current = el.scrollHeight
    }
  }, [messages, streamMessage, workflowEvents.length, planSteps, evidence, outlinePages, autoScrollEnabled])

  const isGenerating = isGeneratingStage(currentStage)
  const isRunning = isTaskRunningStage(currentStage, confirmationKind)
  const isPaused = parsedCurrentStage === 'PAUSED'
  const inClarifyPipeline = ['INTENT_PARSED', 'CLARIFYING'].includes(parsedCurrentStage)
  const inGuideMode = isGuideModeStage(currentStage, confirmationKind)
  const showOutlineEditor = confirmationKind === 'outline'
  const showInlineTrace =
    inClarifyPipeline &&
    confirmationKind !== 'clarification' &&
    clarifyTraceStream.length > 0

  const showClarificationHistory = shouldShowClarificationHistory(snapshot, confirmationKind)
  const showFailureControlCard = shouldShowFailureControlCard(currentStage)
  const showGateControlCard = shouldShowGateControlCard(currentStage, confirmationKind)
  const showOutlineReadOnly =
    outlinePages.length > 0 &&
    confirmationKind !== 'outline' &&
    (showFailureControlCard ||
      ['OUTLINE_CONFIRMED', 'THEME_DRAFTED', 'STYLE_CONFIRMED', 'SLIDE_PLANNING', 'CONTENT_GENERATING', 'ASSET_GENERATING', 'HTML_RENDERING', 'VERIFYING', 'PREVIEW_READY', 'DONE'].includes(
        parsedCurrentStage
      ))

  useEffect(() => {
    outlineFetchKeyRef.current = null
  }, [taskId])

  useEffect(() => {
    if (!taskId || confirmationKind !== 'outline') return
    if (outlinePages.length > 0) return
    const fetchKey = `${taskId}:outline`
    if (outlineFetchKeyRef.current === fetchKey) return
    outlineFetchKeyRef.current = fetchKey
    void refreshWorkflowArtifacts(taskId)
  }, [taskId, confirmationKind, outlinePages.length, refreshWorkflowArtifacts])

  const timelineInput = useMemo<AgentTimelineInput>(
    () => ({
      workflowEvents,
      planSteps,
      snapshot,
      evidence,
      slides,
      pageStatuses,
      outlinePageCount: outlinePages.length,
      currentStage,
      streamMessage,
    }),
    [
      workflowEvents,
      planSteps,
      snapshot,
      evidence,
      pageStatuses,
      currentStage,
      streamMessage,
      slides,
      outlinePages.length,
    ]
  )

  useEffect(() => {
    if (!clarifyError) return
    message.error(clarifyError)
    clearClarifyError()
  }, [clarifyError, clearClarifyError])

  const handleSend = useCallback(async () => {
    if (!taskId || !input.trim() || sending || isRunning) return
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
        if (canRegenerateSlideFromChat(currentStage) && slideIndex != null) {
          const regRes = await regenerateSlide(taskId, slideIndex, content)
          if (regRes.code === 200) {
            useWorkspaceStore.setState({ currentSlideIndex: slideIndex })
            if (task) {
              onTaskUpdate({
                ...task,
                status: 'regenerating',
                ui_step: 5,
                current_stage: 'EDITING',
              })
            }
          } else {
            message.error(regRes.message)
          }
        }
        // SSE events will drive snapshot/stage updates; no loadWorkspace here to avoid race
      } else {
        message.error(res.message)
      }
    } catch {
      message.error('发送失败')
    } finally {
      setSending(false)
    }
  }, [taskId, input, sending, isRunning, currentStage, task, onTaskUpdate, onRefreshTask, loadWorkspace])

  const handlePause = useCallback(async () => {
    if (!taskId || pauseBusy) return
    setPauseBusy(true)
    try {
      const res = await pauseTask(taskId)
      if (res.code === 200) {
        onRefreshTask()
        void loadWorkspace(taskId)
      } else {
        message.error(res.message || '暂停失败')
      }
    } catch {
      message.error('暂停失败')
    } finally {
      setPauseBusy(false)
    }
  }, [taskId, pauseBusy, onRefreshTask, loadWorkspace])

  const handleResume = useCallback(async () => {
    if (!taskId || pauseBusy) return
    setPauseBusy(true)
    try {
      const res = await resumeTask(taskId)
      if (res.code === 200) {
        onRefreshTask()
        void loadWorkspace(taskId)
      } else {
        message.error(res.message || '继续失败')
      }
    } catch {
      message.error('继续失败')
    } finally {
      setPauseBusy(false)
    }
  }, [taskId, pauseBusy, onRefreshTask, loadWorkspace])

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

  const handleConfirmOutline = useCallback(async () => {
    if (!taskId || submittingAction) return
    setSubmittingAction('outline-confirm')
    try {
      const res = await confirmOutline(taskId)
      if (res.code === 200) {
        void loadWorkspace(taskId)
        onRefreshTask()
      } else {
        message.error(res.message)
      }
    } catch {
      message.error('确认大纲失败')
    } finally {
      setSubmittingAction(null)
    }
  }, [taskId, submittingAction, setSubmittingAction, loadWorkspace, onRefreshTask])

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

  const getPlaceholder = () =>
    isRunning
      ? '任务正在生成中，请稍候…'
      : inputPlaceholderForStage(currentStage, isGenerating)

  const renderOutlineReadOnly = () => {
    if (!showOutlineReadOnly) return null
    return (
      <div className={styles.card}>
        <div className={styles.cardLabel}>大纲 · 已生成</div>
        <div className={styles.outlineTreeWrap}>
          <Tree
            blockNode
            selectable={false}
            treeData={treeData}
            titleRender={(node) => {
              const page = localPages.find((p) => p.id === node.key)
              if (!page) return null
              return renderOutlinePageRow(page, false)
            }}
          />
        </div>
      </div>
    )
  }

  const renderOutlineEditor = () => {
    if (!showOutlineEditor) return null
    if (outlinePages.length === 0) {
      return (
        <div className={`${styles.card} ${styles.cardActive}`}>
          <div className={styles.cardLabel}>大纲 · 待确认</div>
          <div className={styles.streamEmpty}>正在加载大纲…</div>
          <Button type="link" onClick={() => taskId && void refreshWorkflowArtifacts(taskId)}>
            重新加载
          </Button>
        </div>
      )
    }
    return (
      <div className={`${styles.card} ${styles.cardActive}`}>
        <div className={styles.cardLabel}>大纲 · 待确认</div>
        <div className={styles.outlineTreeWrap}>
          <Tree
            draggable
            blockNode
            treeData={treeData}
            onDrop={handleTreeDrop}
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
                  {renderOutlinePageRow(page, true)}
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
                </div>
              )
            }}
          />
        </div>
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
          loading={submittingAction === 'outline-confirm'}
          disabled={!!submittingAction || savingOutline}
          onClick={() => void handleConfirmOutline()}
        >
          确认大纲，继续生成
        </Button>
      </div>
    )
  }

  if (!taskId) {
    return (
      <section className={styles.stream}>
        <div className={styles.streamEmpty}>选择左侧任务或点击「新建任务」开始</div>
      </section>
    )
  }

  return (
    <div className={styles.streamColumn}>
      <div className={styles.stream} ref={streamRef}>
        {loading && messages.length === 0 ? (
          <div className={styles.streamEmpty}>加载中…</div>
        ) : null}

        {!loading && workspaceLoadError ? (
          <div className={styles.streamEmpty}>
            {workspaceLoadError}
            <Button type="link" onClick={() => void loadWorkspace(taskId)}>
              重试
            </Button>
          </div>
        ) : null}

        {messages.map((msg) => {
          if ((inClarifyPipeline || inGuideMode) && msg.role === 'assistant') return null
          return msg.role === 'user' ? (
            <div key={msg.id} className={styles.bubbleUser}>
              {msg.content}
            </div>
          ) : (
            <div key={msg.id} className={styles.bubbleAssistant}>
              {msg.content}
            </div>
          )
        })}

        {showInlineTrace ? (
          <ClarificationTraceList
            events={clarifyTraceStream}
            elapsedMs={clarifyTraceElapsedMs ?? undefined}
          />
        ) : null}

        {taskId && showGateControlCard ? (
          <ConfirmationCard
            taskId={taskId}
            kind={confirmationKind}
            snapshot={snapshot}
            taskDetail={taskDetail}
            onRefresh={onRefreshTask}
          />
        ) : null}

        {taskId && showClarificationHistory ? <ClarificationHistory taskId={taskId} /> : null}

        <AgentTimeline input={timelineInput} hideDuringClarify={inGuideMode || inClarifyPipeline} />

        {renderOutlineEditor()}

        {renderOutlineReadOnly()}

        {taskId && showFailureControlCard ? (
          <ConfirmationCard
            taskId={taskId}
            kind={confirmationKind}
            snapshot={snapshot}
            taskDetail={taskDetail}
            onRefresh={onRefreshTask}
          />
        ) : null}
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
            disabled={isRunning || !!submittingAction}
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
            disabled={isRunning || !!submittingAction}
            style={isRunning ? { opacity: 0.6 } : undefined}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault()
                void handleSend()
              }
            }}
          />
          {isRunning ? (
            <button
              className={styles.pauseBtn}
              title="暂停任务"
              aria-label="暂停任务"
              disabled={pauseBusy}
              onClick={() => void handlePause()}
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
                <rect x="6" y="5" width="4" height="14" rx="1" />
                <rect x="14" y="5" width="4" height="14" rx="1" />
              </svg>
            </button>
          ) : isPaused ? (
            <button
              className={styles.sendBtn}
              title="继续任务"
              aria-label="继续任务"
              disabled={pauseBusy}
              onClick={() => void handleResume()}
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
                <path d="M8 5v14l11-7z" />
              </svg>
            </button>
          ) : (
            <button
              className={styles.sendBtn}
              title="发送"
              aria-label="发送"
              disabled={sending || !input.trim()}
              onClick={() => void handleSend()}
            >
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M22 2L11 13M22 2l-7 20-4-9-9-4 20-7z" />
              </svg>
            </button>
          )}
        </div>
      </div>
    </div>
  )
}

export default TaskStream
