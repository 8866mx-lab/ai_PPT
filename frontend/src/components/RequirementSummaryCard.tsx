import React, { useState } from 'react'
import { Input, Tag } from 'antd'
import type { RequirementSummaryItem } from '@/types'
import styles from './RequirementSummaryCard.module.css'

interface RequirementSummaryCardProps {
  items: RequirementSummaryItem[]
  onEditField?: (field: string, value: string) => void
  editable?: boolean
  compact?: boolean
}

const RequirementSummaryCard: React.FC<RequirementSummaryCardProps> = ({
  items,
  onEditField,
  editable = true,
  compact = false,
}) => {
  const [editingField, setEditingField] = useState<string | null>(null)
  const [draft, setDraft] = useState('')

  if (!items.length) return null

  return (
    <div className={`${styles.card} ${compact ? styles.compact : ''}`}>
      <h4 className={styles.title}>需求摘要</h4>
      <ul className={styles.list}>
        {items.map((item) => (
          <li key={item.field} className={styles.row}>
            <span className={styles.label}>{item.label}</span>
            {editingField === item.field ? (
              <Input
                size="small"
                value={draft}
                autoFocus
                onChange={(e) => setDraft(e.target.value)}
                onBlur={() => {
                  if (draft.trim() && onEditField) onEditField(item.field, draft.trim())
                  setEditingField(null)
                }}
                onPressEnter={() => {
                  if (draft.trim() && onEditField) onEditField(item.field, draft.trim())
                  setEditingField(null)
                }}
              />
            ) : (
              <button
                type="button"
                className={styles.valueBtn}
                disabled={!editable || !onEditField}
                onClick={() => {
                  if (!editable || !onEditField) return
                  setEditingField(item.field)
                  setDraft(item.value)
                }}
              >
                {item.value || '—'}
              </button>
            )}
            {item.isDefault ? (
              <Tag className={styles.defaultTag} color="default">
                默认
              </Tag>
            ) : null}
          </li>
        ))}
      </ul>
    </div>
  )
}

export default RequirementSummaryCard
