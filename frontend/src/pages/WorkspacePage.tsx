import React, { useEffect, useState, useCallback, useRef } from 'react'
import { message } from 'antd'
import { useParams, useNavigate } from 'react-router-dom'
import TopBar from '@/components/TopBar'
import Sidebar from '@/components/Sidebar'
import TaskStream from '@/components/TaskStream'
import SlidePanel from '@/components/SlidePanel'
import SettingsDrawer from '@/components/SettingsDrawer'
import { useTaskStore } from '@/stores/useTaskStore'
import { useWorkspaceStore } from '@/stores/useWorkspaceStore'
import { connectTaskStream } from '@/services/streamService'
import type { TaskListItem } from '@/types'
import { shouldShowRightPanel } from '@/utils/previewPanel'
import styles from './WorkspacePage.module.css'

const WorkspacePage: React.FC = () => {
  const { taskId } = useParams<{ taskId?: string }>()
  const navigate = useNavigate()

  const { tasks, activeTaskId, loading: tasksLoading, error: tasksError, fetchTasks, addTask, removeTask, setActiveTask, updateTaskInList } =
    useTaskStore()

  const {
    loadWorkspace,
    reset,
    refreshSlides,
    handleStreamEvent,
    setStreamConnected,
    setStreamReconnecting,
    lastEventSequence,
  } = useWorkspaceStore()

  const lastSeqRef = useRef(0)
  const handleTaskUpdateRef = useRef<(patch: Partial<TaskListItem> & { id: string }) => void>(() => {})
  const activeTaskFromListRef = useRef<TaskListItem | null>(null)

  const [searchKeyword, setSearchKeyword] = useState('')
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [localTask, setLocalTask] = useState<TaskListItem | null>(null)

  useEffect(() => {
    void fetchTasks()
  }, [fetchTasks])

  useEffect(() => {
    if (taskId) {
      setActiveTask(taskId)
    } else {
      setActiveTask(null)
    }
  }, [taskId, setActiveTask])

  useEffect(() => {
    if (taskId) {
      lastSeqRef.current = 0
      void loadWorkspace(taskId)
    } else {
      reset()
      setLocalTask(null)
    }
  }, [taskId, loadWorkspace, reset])

  useEffect(() => {
    if (!taskId) return

    lastSeqRef.current = lastEventSequence
  }, [taskId, lastEventSequence])

  const activeTaskFromList = tasks.find((t) => t.id === activeTaskId) ?? null
  const activeTask = localTask ?? activeTaskFromList

  const handleTaskUpdate = useCallback(
    (patch: Partial<TaskListItem> & { id: string }) => {
      updateTaskInList(patch.id, patch)
      setLocalTask((prev) => {
        const base = prev ?? activeTaskFromListRef.current
        if (!base || base.id !== patch.id) return prev
        return { ...base, ...patch }
      })
    },
    [updateTaskInList]
  )

  handleTaskUpdateRef.current = handleTaskUpdate

  const handleRefreshTask = useCallback(() => {
    void fetchTasks(searchKeyword || undefined)
  }, [fetchTasks, searchKeyword])

  useEffect(() => {
    if (!taskId) return

    setStreamConnected(false)
    const disconnect = connectTaskStream(
      taskId,
      (event) => {
        handleStreamEvent(taskId, event, (patch) => handleTaskUpdateRef.current(patch))
        lastSeqRef.current = useWorkspaceStore.getState().lastEventSequence
        if (event.event === 'slide_ready') {
          void refreshSlides(taskId)
        }
      },
      {
        getAfterSequence: () => lastSeqRef.current,
        onConnected: () => {
          setStreamConnected(true)
          setStreamReconnecting(false)
        },
        onReconnecting: () => {
          message.warning({ content: '连接中断，正在重连…', duration: 3 })
        },
      }
    )

    return () => {
      disconnect()
      setStreamConnected(false)
      setStreamReconnecting(false)
    }
    // SSE 连接只随 taskId 建立/销毁；回调走 ref，避免 task 更新触发反复重连
  }, [taskId, handleStreamEvent, refreshSlides, setStreamConnected, setStreamReconnecting])

  useEffect(() => {
    activeTaskFromListRef.current = activeTaskFromList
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
      return
    }
    message.error('创建任务失败，请确认后端已启动')
    void fetchTasks(searchKeyword || undefined)
    if (taskId) {
      void loadWorkspace(taskId)
    }
  }, [addTask, navigate, fetchTasks, searchKeyword, taskId, loadWorkspace])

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

  const { slides } = useWorkspaceStore()

  const showRightPanel = shouldShowRightPanel(slides)

  const topBarTitle = activeTask
    ? activeTask.scene_type === 'course_lecture'
      ? `${activeTask.title} · 课程讲义`
      : activeTask.scene_type === 'work_report'
        ? `${activeTask.title} · 工作汇报`
        : activeTask.title
    : ''

  return (
    <div className={styles.app}>
      <TopBar title={topBarTitle} />
      <div className={`${styles.main} ${!showRightPanel ? styles.mainCentered : ''}`}>
        <Sidebar
          tasks={tasks}
          activeTaskId={activeTaskId}
          searchKeyword={searchKeyword}
          tasksLoading={tasksLoading}
          tasksError={tasksError}
          onRetryTasks={() => void fetchTasks(searchKeyword || undefined)}
          onSearchChange={handleSearchChange}
          onNewTask={() => void handleNewTask()}
          onSelectTask={handleSelectTask}
          onDeleteTask={(id) => void handleDeleteTask(id)}
          onOpenSettings={() => setSettingsOpen(true)}
        />

        <section className={`${styles.center} ${!showRightPanel ? styles.centerFocused : ''}`}>
          <TaskStream
            taskId={taskId ?? null}
            task={activeTask}
            onTaskUpdate={(task) => handleTaskUpdate(task)}
            onRefreshTask={handleRefreshTask}
          />
        </section>

        {showRightPanel ? <SlidePanel task={activeTask} /> : null}
      </div>

      <SettingsDrawer open={settingsOpen} onClose={() => setSettingsOpen(false)} />
    </div>
  )
}

export default WorkspacePage
