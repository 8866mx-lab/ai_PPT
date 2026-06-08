import React from 'react'
import type { UiStep } from '@/types'
import { UI_STEP_LABELS } from '@/types/task'
import styles from './TopBar.module.css'

interface TopBarProps {
  title?: string
  activeStep: UiStep
}

const STEPS: UiStep[] = [1, 2, 3, 4, 5, 6]

const TopBar: React.FC<TopBarProps> = ({ title, activeStep }) => {
  return (
    <header className={styles.topbar}>
      <div className={styles.topbarLeft} />
      <div className={styles.topbarTitle}>
        {title || ''}
      </div>
      <div className={styles.steps}>
        {STEPS.map((step, idx) => {
          const isDone = step < activeStep
          const isActive = step === activeStep
          return (
            <React.Fragment key={step}>
              <div
                className={[
                  styles.step,
                  isDone ? styles.done : '',
                  isActive ? styles.active : '',
                ].join(' ')}
                title={UI_STEP_LABELS[step]}
              >
                {step}
              </div>
              {idx < STEPS.length - 1 && (
                <div className={[styles.stepLine, isDone ? styles.done : ''].join(' ')} />
              )}
            </React.Fragment>
          )
        })}
      </div>
    </header>
  )
}

export default TopBar
