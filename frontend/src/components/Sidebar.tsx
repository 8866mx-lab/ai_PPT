import React, { useState, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import { Modal } from 'antd'
import type { TaskListItem } from '@/types'
import styles from './Sidebar.module.css'

interface SidebarProps {
  tasks: TaskListItem[]
  activeTaskId: string | null
  searchKeyword: string
  tasksLoading?: boolean
  tasksError?: string | null
  onRetryTasks?: () => void
  onSearchChange: (keyword: string) => void
  onNewTask: () => void
  onSelectTask: (taskId: string) => void
  onDeleteTask: (taskId: string) => void
  onOpenSettings: () => void
}

const SCENE_TYPE_LABELS: Record<TaskListItem['scene_type'], string> = {
  work_report: '工作汇报',
  course_lecture: '课程讲义',
  general: '通用',
}

const STATUS_LABELS: Record<string, string> = {
  created: '新建',
  understanding: '理解中',
  clarifying: '澄清中',
  planning: '规划中',
  collecting: '素材收集',
  summarizing: '证据归纳',
  outlining: '大纲生成',
  awaiting_outline_confirm: '待确认大纲',
  slide_planning: '幻灯片规划',
  asset_matching: '配图匹配',
  generating_html: '生成中',
  verifying: '验证中',
  completed: '已完成',
  regenerating: '重新生成',
  failed: '失败',
}

const Sidebar: React.FC<SidebarProps> = ({
  tasks,
  activeTaskId,
  searchKeyword,
  tasksLoading,
  tasksError,
  onRetryTasks,
  onSearchChange,
  onNewTask,
  onSelectTask,
  onDeleteTask,
  onOpenSettings,
}) => {
  const navigate = useNavigate()
  const [hoverTaskId, setHoverTaskId] = useState<string | null>(null)
  const [deleteTargetId, setDeleteTargetId] = useState<string | null>(null)
  const [deleteConfirmOpen, setDeleteConfirmOpen] = useState(false)

  const handleSelectTask = useCallback(
    (taskId: string) => {
      onSelectTask(taskId)
      navigate(`/workspace/${taskId}`)
    },
    [onSelectTask, navigate]
  )

  const handleDeleteClick = useCallback((e: React.MouseEvent, taskId: string) => {
    e.stopPropagation()
    setDeleteTargetId(taskId)
    setDeleteConfirmOpen(true)
  }, [])

  const handleDeleteConfirm = useCallback(() => {
    if (deleteTargetId) {
      onDeleteTask(deleteTargetId)
    }
    setDeleteConfirmOpen(false)
    setDeleteTargetId(null)
  }, [deleteTargetId, onDeleteTask])

  const handleDeleteCancel = useCallback(() => {
    setDeleteConfirmOpen(false)
    setDeleteTargetId(null)
  }, [])

  return (
    <aside className={styles.sidebar}>
      <div className={styles.sidebarHeader}>
        <span className={styles.logo}>PPT</span>
        <button className={styles.iconBtn} title="折叠侧栏" aria-label="折叠">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M15 18l-6-6 6-6" />
          </svg>
        </button>
      </div>

      <div className={styles.sidebarBody}>
        <button className={styles.btnPrimary} onClick={onNewTask}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M12 5v14M5 12h14" />
          </svg>
          新建任务
        </button>

        <div className={styles.searchBox}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="11" cy="11" r="8" />
            <path d="M21 21l-4.35-4.35" />
          </svg>
          <input
            type="text"
            placeholder="搜索会话"
            value={searchKeyword}
            onChange={(e) => onSearchChange(e.target.value)}
          />
        </div>

        <div className={styles.chatList}>
          {tasksLoading ? (
            <div className={styles.emptyList}>加载任务列表…</div>
          ) : tasksError ? (
            <button type="button" className={styles.errorList} onClick={onRetryTasks}>
              {tasksError}，点击重试
            </button>
          ) : tasks.length === 0 ? (
            <div className={styles.emptyList}>暂无任务</div>
          ) : null}
          {tasks.map((task) => (
            <div
              key={task.id}
              className={[
                styles.chatItem,
                task.id === activeTaskId ? styles.active : '',
              ].join(' ')}
              onClick={() => handleSelectTask(task.id)}
              onMouseEnter={() => setHoverTaskId(task.id)}
              onMouseLeave={() => setHoverTaskId(null)}
            >
              <div className={styles.chatItemContent}>
                <div className={styles.chatItemTitle}>{task.title}</div>
                <div className={styles.chatItemMeta}>
                  <span className={styles.sceneTag}>{SCENE_TYPE_LABELS[task.scene_type]}</span>
                  <span className={styles.statusBadge}>
                    {['slide_planning', 'asset_matching', 'generating_html', 'verifying', 'regenerating'].includes(task.status) && task.page_count > 0
                      ? `生成中 · 第 ${task.slide_count || 1}/${task.page_count} 页`
                      : STATUS_LABELS[task.status] ?? task.status}
                  </span>
                </div>
              </div>
              {hoverTaskId === task.id && (
                <button
                  className={styles.deleteBtn}
                  title="删除"
                  aria-label="删除任务"
                  onClick={(e) => handleDeleteClick(e, task.id)}
                >
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6" />
                  </svg>
                </button>
              )}
            </div>
          ))}
        </div>
      </div>

      <div className={styles.sidebarFooter} onClick={onOpenSettings} role="button" tabIndex={0} onKeyDown={(e) => e.key === 'Enter' && onOpenSettings()}>
        <div className={styles.avatar}>用</div>
        <span>本地用户</span>
      </div>

      <Modal
        title="确认删除"
        open={deleteConfirmOpen}
        onOk={handleDeleteConfirm}
        onCancel={handleDeleteCancel}
        okText="确认删除"
        cancelText="取消"
        okButtonProps={{ danger: true }}
      >
        <p>确定要删除该任务吗？删除后不可恢复。</p>
      </Modal>
    </aside>
  )
}

export default Sidebar
