import React, { useEffect, useState, useCallback } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import TopBar from '@/components/TopBar'
import Sidebar from '@/components/Sidebar'
import TaskStream from '@/components/TaskStream'
import SlidePanel from '@/components/SlidePanel'
import SettingsDrawer from '@/components/SettingsDrawer'
import { useTaskStore } from '@/stores/useTaskStore'
import { useWorkspaceStore } from '@/stores/useWorkspaceStore'
import { connectTaskStream } from '@/services/streamService'
import type { TaskListItem, UiStep } from '@/types'
import styles from './WorkspacePage.module.css'

const WorkspacePage: React.FC = () => {
  const { taskId } = useParams<{ taskId?: string }>()
  const navigate = useNavigate()

  const { tasks, activeTaskId, fetchTasks, addTask, removeTask, setActiveTask, updateTaskInList } =
    useTaskStore()

  const { loadWorkspace, reset, handleStreamEvent } = useWorkspaceStore()

  const [searchKeyword, setSearchKeyword] = useState('')
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [localTask, setLocalTask] = useState<TaskListItem | null>(null)

  useEffect(() => {
    void fetchTasks()
  }, [fetchTasks])

  useEffect(() => {
    if (taskId) {
      setActiveTask(taskId)
    }
  }, [taskId, setActiveTask])

  useEffect(() => {
    if (taskId) {
      void loadWorkspace(taskId)
    } else {
      reset()
      setLocalTask(null)
    }
  }, [taskId, loadWorkspace, reset])

  const activeTaskFromList = tasks.find((t) => t.id === activeTaskId) ?? null
  const activeTask = localTask ?? activeTaskFromList
  const activeStep: UiStep = activeTask ? activeTask.ui_step : 1

  const handleTaskUpdate = useCallback(
    (patch: Partial<TaskListItem> & { id: string }) => {
      updateTaskInList(patch.id, patch)
      setLocalTask((prev) => {
        const base = prev ?? activeTaskFromList
        if (!base || base.id !== patch.id) return prev
        return { ...base, ...patch }
      })
    },
    [updateTaskInList, activeTaskFromList]
  )

  const handleRefreshTask = useCallback(() => {
    void fetchTasks(searchKeyword || undefined)
  }, [fetchTasks, searchKeyword])

  useEffect(() => {
    if (!taskId) return
    const disconnect = connectTaskStream(taskId, (event) => {
      handleStreamEvent(taskId, event, handleTaskUpdate)
      if (event.event === 'status' || event.event === 'slide_ready' || event.event === 'agent_error') {
        void loadWorkspace(taskId)
      }
    })
    return disconnect
  }, [taskId, handleStreamEvent, handleTaskUpdate, loadWorkspace])

  const AGENT_POLL_STATUSES = [
    'understanding',
    'clarifying',
    'planning',
    'collecting',
    'summarizing',
    'outlining',
    'slide_planning',
    'asset_matching',
    'generating_html',
    'verifying',
    'regenerating',
  ] as const

  useEffect(() => {
    if (!taskId || !activeTask) return
    if (!AGENT_POLL_STATUSES.includes(activeTask.status as (typeof AGENT_POLL_STATUSES)[number])) {
      return
    }
    const timer = window.setInterval(() => {
      void loadWorkspace(taskId)
      void fetchTasks()
    }, 3000)
    return () => window.clearInterval(timer)
  }, [taskId, activeTask?.status, loadWorkspace, fetchTasks])

  useEffect(() => {
    if (activeTaskFromList) {
      setLocalTask(activeTaskFromList)
    }
  }, [activeTaskFromList])

  const handleSearchChange = useCallback(
    (keyword: string) => {
      setSearchKeyword(keyword)
      void fetchTasks(keyword || undefined)
    },
    [fetchTasks]
  )

  const handleNewTask = useCallback(async () => {
    const newTask = await addTask()
    if (newTask) {
      navigate(`/workspace/${newTask.id}`)
    }
  }, [addTask, navigate])

  const handleSelectTask = useCallback(
    (id: string) => {
      setActiveTask(id)
    },
    [setActiveTask]
  )

  const handleDeleteTask = useCallback(
    async (id: string) => {
      await removeTask(id)
      if (activeTaskId === id) {
        reset()
        navigate('/')
      }
    },
    [removeTask, activeTaskId, navigate, reset]
  )

  const topBarTitle = activeTask
    ? activeTask.scene_type === 'course_lecture'
      ? `${activeTask.title} · 课程讲义`
      : activeTask.scene_type === 'work_report'
        ? `${activeTask.title} · 工作汇报`
        : activeTask.title
    : ''

  return (
    <div className={styles.app}>
      <TopBar title={topBarTitle} activeStep={activeStep} />
      <div className={styles.main}>
        <Sidebar
          tasks={tasks}
          activeTaskId={activeTaskId}
          searchKeyword={searchKeyword}
          onSearchChange={handleSearchChange}
          onNewTask={() => void handleNewTask()}
          onSelectTask={handleSelectTask}
          onDeleteTask={(id) => void handleDeleteTask(id)}
          onOpenSettings={() => setSettingsOpen(true)}
        />

        <section className={styles.center}>
          <div className={styles.centerHeader}>Task Stream</div>
          <TaskStream
            taskId={taskId ?? activeTaskId}
            task={activeTask}
            onTaskUpdate={(task) => handleTaskUpdate(task)}
            onRefreshTask={handleRefreshTask}
          />
        </section>

        <SlidePanel task={activeTask} />
      </div>

      <SettingsDrawer open={settingsOpen} onClose={() => setSettingsOpen(false)} />
    </div>
  )
}

export default WorkspacePage
