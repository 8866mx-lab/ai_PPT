import React, { useCallback, useEffect, useState } from 'react'
import { Button, message, Modal } from 'antd'
import type { ClarificationFormData, ConfirmationKind, TaskDetailData, TaskSnapshotData } from '@/types'
import {
  cancelTask,
  confirmRequirements,
  getClarification,
  resumeTask,
  retryTask,
  submitClarification,
} from '@/services/workflowService'
import { useWorkspaceStore } from '@/stores/useWorkspaceStore'
import { parseTaskStage } from '@/types'
import ClarificationGuide from './ClarificationGuide'
import styles from './ConfirmationCard.module.css'

interface ConfirmationCardProps {
  taskId: string
  kind: ConfirmationKind
  snapshot: TaskSnapshotData | null
  taskDetail: TaskDetailData | null
  onRefresh: () => void
}

const ConfirmationCard: React.FC<ConfirmationCardProps> = ({
  taskId,
  kind,
  snapshot,
  onRefresh,
}) => {
  const { submittingAction, setSubmittingAction, loadWorkspace } = useWorkspaceStore()
  const [answers, setAnswers] = useState<Record<string, unknown>>({})
  const [form, setForm] = useState<ClarificationFormData | null>(null)
  const [formLoading, setFormLoading] = useState(false)
  const [formLoadError, setFormLoadError] = useState<string | null>(null)
  const [cancelOpen, setCancelOpen] = useState(false)

  const stage = snapshot ? parseTaskStage(snapshot.current_stage) : 'INIT'
  const sp = snapshot?.stage_progress ?? {}

  const fetchClarification = useCallback(() => {
    setFormLoading(true)
    setFormLoadError(null)
    void getClarification(taskId)
      .then((res) => {
        if (res.code === 200 && res.data?.form) {
          setForm(res.data.form)
          return
        }
        const msg = res.message || '澄清信息加载失败'
        setFormLoadError(msg)
        message.error(msg)
      })
      .catch(() => {
        const msg = '系统异常，请重试'
        setFormLoadError(msg)
        message.error(msg)
      })
      .finally(() => setFormLoading(false))
  }, [taskId])

  useEffect(() => {
    if (kind !== 'clarification') return
    fetchClarification()
  }, [kind, taskId, fetchClarification])

  const runAction = useCallback(
    async (key: string, fn: () => Promise<{ code: number; message: string }>) => {
      if (submittingAction) return
      setSubmittingAction(key)
      try {
        const res = await fn()
        if (res.code === 200) {
          void loadWorkspace(taskId)
          onRefresh()
        } else {
          message.error(res.message)
        }
      } catch {
        message.error('操作失败')
      } finally {
        setSubmittingAction(null)
      }
    },
    [submittingAction, setSubmittingAction, loadWorkspace, taskId, onRefresh]
  )

  const handleAnswerChange = useCallback((field: string, value: unknown) => {
    setAnswers((prev) => ({ ...prev, [field]: value }))
  }, [])

  if (stage === 'PAUSED') {
    return (
      <div className={styles.card}>
        <h3 className={styles.title}>任务已暂停</h3>
        <p className={styles.desc}>恢复后将从上次检查点继续执行。</p>
        <Button
          type="primary"
          loading={submittingAction === 'resume'}
          disabled={!!submittingAction}
          onClick={() => void runAction('resume', () => resumeTask(taskId))}
        >
          恢复任务
        </Button>
      </div>
    )
  }

  if (stage === 'FAILED_RETRYABLE') {
    const errMsg =
      (snapshot?.last_error?.message as string) ||
      (sp.message as string) ||
      '生成过程中出现错误'
    return (
      <div className={`${styles.card} ${styles.error}`}>
        <h3 className={styles.title}>生成失败</h3>
        <p className={styles.desc}>{errMsg}</p>
        <div className={styles.actions}>
          <Button
            type="primary"
            loading={submittingAction === 'retry'}
            disabled={!!submittingAction}
            onClick={() => void runAction('retry', () => retryTask(taskId))}
          >
            重试
          </Button>
          <Button danger disabled={!!submittingAction} onClick={() => setCancelOpen(true)}>
            取消任务
          </Button>
        </div>
        <Modal
          title="确认取消任务？"
          open={cancelOpen}
          onOk={() => {
            setCancelOpen(false)
            void runAction('cancel', () => cancelTask(taskId))
          }}
          onCancel={() => setCancelOpen(false)}
          okText="确认取消"
          cancelText="返回"
        >
          取消后任务将停止执行，当前进度会保留在快照中。
        </Modal>
      </div>
    )
  }

  if (!kind) return null

  if (kind === 'clarification') {
    if (formLoadError) {
      return (
        <div className={styles.guideShell}>
          <p className={styles.desc}>{formLoadError}</p>
          <Button type="primary" onClick={fetchClarification}>
            重试
          </Button>
        </div>
      )
    }
    if (formLoading || !form) {
      return (
        <div className={styles.guideShell}>
          <p className={styles.desc}>正在加载澄清信息…</p>
        </div>
      )
    }
    return (
      <div className={styles.guideShell}>
        <ClarificationGuide
          form={form}
          answers={answers}
          onAnswerChange={handleAnswerChange}
          submittingAction={submittingAction}
          onSubmitAnswers={() =>
            void runAction('clarify-submit', () => submitClarification(taskId, answers, 'manual'))
          }
          onAutoSubmitAnswers={() =>
            void runAction('clarify-submit', () => submitClarification(taskId, answers, 'auto_timeout'))
          }
          onConfirmDefaults={() =>
            void runAction('clarify-defaults', () => confirmRequirements(taskId))
          }
        />
      </div>
    )
  }

  if (kind === 'theme') {
    return null
  }

  return null
}

export default ConfirmationCard
