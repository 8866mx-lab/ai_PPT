import React, { useCallback } from 'react'
import type { ClarificationOption, ClarificationQuestion } from '@/types'
import styles from './ClarificationWizard.module.css'

interface ClarificationWizardProps {
  questions: ClarificationQuestion[]
  answers: Record<string, unknown>
  onChange: (field: string, value: unknown) => void
  disabled?: boolean
  /** 默认/自动提交路径：选项以「系统默认」样式展示，非用户点选高亮 */
  showAsSystemDefaults?: boolean
}

const ClarificationWizard: React.FC<ClarificationWizardProps> = ({
  questions,
  answers,
  onChange,
  disabled,
  showAsSystemDefaults = false,
}) => {
  const selectOption = useCallback(
    (field: string, card: ClarificationOption) => {
      onChange(field, card.value ?? card.label)
    },
    [onChange]
  )

  if (!questions.length) return null

  return (
    <div className={styles.agentForm}>
      <header className={styles.formHeader}>
        <span className={styles.formIcon} aria-hidden>
          ✎
        </span>
        <span className={styles.formTitle}>询问演示文稿细节</span>
      </header>

      <div className={styles.formBody}>
        {questions.map((q) => {
          const selected = answers[q.field]
          const title = q.groupTitle || q.question

          return (
            <section key={q.questionId} className={styles.fieldBlock}>
              <h5 className={styles.fieldTitle}>{title}</h5>
              {q.reason ? <p className={styles.fieldHint}>{q.reason}</p> : null}

              {q.type === 'card_choice' && (q.optionCards?.length ?? 0) > 0 ? (
                <div className={styles.pillRow}>
                  {(q.optionCards ?? []).map((card) => {
                    const isSelected = selected === card.value || selected === card.label
                    const pillClass = showAsSystemDefaults
                      ? `${styles.pill} ${styles.pillDefault}`
                      : `${styles.pill} ${isSelected ? styles.pillSelected : ''}`
                    return (
                      <button
                        key={card.optionId}
                        type="button"
                        className={pillClass}
                        disabled={disabled}
                        onClick={() => selectOption(q.field, card)}
                      >
                        {card.label}
                        {showAsSystemDefaults ? '（默认）' : ''}
                      </button>
                    )
                  })}
                </div>
              ) : (
                <textarea
                  className={styles.textInput}
                  rows={2}
                  placeholder="请输入"
                  disabled={disabled}
                  value={String(answers[q.field] ?? '')}
                  onChange={(e) => onChange(q.field, e.target.value)}
                />
              )}
            </section>
          )
        })}
      </div>
    </div>
  )
}

export default ClarificationWizard
