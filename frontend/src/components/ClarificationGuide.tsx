import React, { useCallback, useMemo } from 'react'
import { Button } from 'antd'
import type { ClarificationFormData } from '@/types'
import { useWorkspaceStore } from '@/stores/useWorkspaceStore'
import ClarificationTraceList from './ClarificationTraceList'
import ClarificationWizard from './ClarificationWizard'
import { priorityQuestionsFromForm } from '@/utils/clarificationDisplay'
import { useClarifyAutoSubmit } from '@/hooks/useClarifyAutoSubmit'
import styles from './ConfirmationCard.module.css'

interface ClarificationGuideProps {
  form: ClarificationFormData | null
  answers: Record<string, unknown>
  onAnswerChange: (field: string, value: unknown) => void
  submittingAction: string | null
  onSubmitAnswers: () => void
  onAutoSubmitAnswers: () => void
  onConfirmDefaults: () => void
}

const ClarificationGuide: React.FC<ClarificationGuideProps> = ({
  form,
  answers,
  onAnswerChange,
  submittingAction,
  onSubmitAnswers,
  onAutoSubmitAnswers,
  onConfirmDefaults,
}) => {
  const { clarifyTraceStream, clarifyTraceElapsedMs } = useWorkspaceStore()

  const priorityQuestions = useMemo(() => {
    if (!form) return []
    return priorityQuestionsFromForm(form)
  }, [form])

  const traceEvents = useMemo(() => {
    if (clarifyTraceStream.length > 0) return clarifyTraceStream
    return form?.traceEvents ?? []
  }, [clarifyTraceStream, form?.traceEvents])

  const formReady = Boolean(form && priorityQuestions.length > 0)
  const isSubmitting = Boolean(submittingAction)

  const handleAutoSubmit = useCallback(() => {
    if (!isSubmitting) onAutoSubmitAnswers()
  }, [isSubmitting, onAutoSubmitAnswers])

  const countdownSec = useClarifyAutoSubmit({
    enabled: formReady,
    submitting: isSubmitting,
    onAutoSubmit: handleAutoSubmit,
  })

  const introText = form?.introMessage?.trim() ?? ''

  return (
    <div className={styles.guide}>
      {introText ? <div className={styles.introBubble}>{introText}</div> : null}
      {traceEvents.length > 0 ? (
        <ClarificationTraceList
          events={traceEvents}
          formReady={formReady}
          elapsedMs={clarifyTraceElapsedMs ?? undefined}
        />
      ) : null}
      {priorityQuestions.length > 0 ? (
        <ClarificationWizard
          questions={priorityQuestions}
          answers={answers}
          onChange={onAnswerChange}
          disabled={!!submittingAction}
        />
      ) : null}
      <div className={styles.guideActions}>
        {formReady ? (
          <span className={styles.autoSubmitHint}>
            {countdownSec > 0 ? `${countdownSec}s 后自动提交已填内容` : '正在自动提交…'}
          </span>
        ) : null}
        {priorityQuestions.length > 0 ? (
          <Button
            type="primary"
            loading={submittingAction === 'clarify-submit'}
            disabled={!!submittingAction}
            onClick={onSubmitAnswers}
          >
            提交回答
          </Button>
        ) : null}
        <Button
          type={priorityQuestions.length > 0 ? 'default' : 'primary'}
          loading={submittingAction === 'clarify-defaults'}
          disabled={!!submittingAction}
          onClick={onConfirmDefaults}
        >
          {priorityQuestions.length > 0 ? '全部跳过' : '确认需求并继续'}
        </Button>
      </div>
    </div>
  )
}

export default ClarificationGuide
