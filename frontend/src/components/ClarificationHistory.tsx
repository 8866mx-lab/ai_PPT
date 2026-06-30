import React, { useEffect, useMemo, useRef, useState } from 'react'
import type { ClarificationFormData, RequirementSummaryItem } from '@/types'
import { getClarification } from '@/services/workflowService'
import { useWorkspaceStore } from '@/stores/useWorkspaceStore'
import ClarificationTraceList from './ClarificationTraceList'
import ClarificationWizard from './ClarificationWizard'
import {
  clarificationHistoryNote,
  clarificationHistoryTitle,
  priorityQuestionsFromForm,
  resolveClarificationSubmitMode,
} from '@/utils/clarificationDisplay'
import styles from './ConfirmationCard.module.css'

interface ClarificationHistoryProps {
  taskId: string
}

function answersFromBrief(
  questions: ClarificationFormData['questions'],
  brief: Record<string, unknown> | null | undefined
): Record<string, unknown> {
  if (!brief) return {}
  const out: Record<string, unknown> = {}
  for (const q of questions) {
    const val = brief[q.field]
    if (val != null && val !== '') out[q.field] = val
  }
  return out
}

function answersFromRequirementSummary(
  questions: ClarificationFormData['questions'],
  summary: RequirementSummaryItem[]
): Record<string, unknown> {
  const out: Record<string, unknown> = {}
  for (const q of questions) {
    const item = summary.find((s) => s.field === q.field)
    if (item?.value != null && item.value !== '') out[q.field] = item.value
  }
  return out
}

const ClarificationHistory: React.FC<ClarificationHistoryProps> = ({ taskId }) => {
  const snapshot = useWorkspaceStore((s) => s.snapshot)
  const [form, setForm] = useState<ClarificationFormData | null>(null)
  const [brief, setBrief] = useState<Record<string, unknown> | null>(null)
  const [answers, setAnswers] = useState<Record<string, unknown>>({})
  const [loading, setLoading] = useState(true)
  const fetchedTaskIdRef = useRef<string | null>(null)

  const submitMode = resolveClarificationSubmitMode(snapshot?.stage_progress)
  const isSystemDefaultPath = submitMode !== 'manual'
  const historyNote = clarificationHistoryNote(submitMode)

  useEffect(() => {
    if (fetchedTaskIdRef.current === taskId) return
    fetchedTaskIdRef.current = taskId
    setLoading(true)
    void getClarification(taskId)
      .then((res) => {
        if (res.code === 200 && res.data?.form) {
          setForm(res.data.form)
          setBrief(res.data.brief ?? null)
        }
      })
      .finally(() => setLoading(false))
  }, [taskId])

  useEffect(() => {
    if (!form) return
    const sp = snapshot?.stage_progress ?? {}
    const summary = (sp.requirement_summary as RequirementSummaryItem[] | undefined) ?? []
    if (isSystemDefaultPath && summary.length > 0) {
      setAnswers(answersFromRequirementSummary(form.questions, summary))
    } else {
      setAnswers(answersFromBrief(form.questions, brief))
    }
  }, [form, brief, snapshot?.stage_progress, isSystemDefaultPath])

  const priorityQuestions = useMemo(() => {
    if (!form) return []
    return priorityQuestionsFromForm(form)
  }, [form])

  const traceEvents = form?.traceEvents ?? []

  if (loading || !form || priorityQuestions.length === 0) return null

  return (
    <div className={`${styles.guideShell} ${styles.guideShellDone}`}>
      <div className={styles.guideDoneLabel}>{clarificationHistoryTitle(submitMode)}</div>
      {historyNote ? <p className={styles.historyNote}>{historyNote}</p> : null}
      {!isSystemDefaultPath && form.introMessage?.trim() ? (
        <div className={styles.introBubble}>{form.introMessage.trim()}</div>
      ) : null}
      {traceEvents.length > 0 ? (
        <ClarificationTraceList events={traceEvents} formReady elapsedMs={undefined} />
      ) : null}
      <ClarificationWizard
        questions={priorityQuestions}
        answers={answers}
        onChange={() => {}}
        disabled
        showAsSystemDefaults={isSystemDefaultPath}
      />
    </div>
  )
}

export default ClarificationHistory
