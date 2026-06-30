import { create } from 'zustand'
import type { TaskListItem } from '@/types'
import { getTasks, createTask, deleteTask } from '@/services/taskService'

interface TaskStore {
  tasks: TaskListItem[]
  activeTaskId: string | null
  loading: boolean
  error: string | null

  fetchTasks: (keyword?: string) => Promise<void>
  addTask: () => Promise<TaskListItem | null>
  removeTask: (taskId: string) => Promise<void>
  setActiveTask: (taskId: string | null) => void
  updateTaskInList: (taskId: string, patch: Partial<TaskListItem>) => void
}

export const useTaskStore = create<TaskStore>((set, get) => ({
  tasks: [],
  activeTaskId: null,
  loading: false,
  error: null,

  fetchTasks: async (keyword?: string) => {
    set({ loading: true, error: null })
    try {
      const res = await getTasks(keyword)
      if (res.code === 200) {
        set({ tasks: res.data.items, loading: false })
      } else {
        set({ error: res.message, loading: false })
      }
    } catch {
      set({ error: '加载任务列表失败', loading: false })
    }
  },

  addTask: async () => {
    try {
      const res = await createTask()
      if (res.code === 200) {
        const newTask: TaskListItem = {
          id: res.data.id,
          title: res.data.title,
          scene_type: res.data.scene_type,
          status: res.data.status,
          current_stage: res.data.current_stage,
          ui_step: res.data.ui_step,
          page_count: res.data.page_count,
          slide_count: 0,
          created_at: res.data.created_at,
          updated_at: res.data.updated_at,
        }
        set((state) => ({ tasks: [newTask, ...state.tasks] }))
        return newTask
      }
      return null
    } catch {
      return null
    }
  },

  removeTask: async (taskId: string) => {
    try {
      const res = await deleteTask(taskId)
      if (res.code === 200 && res.data.deleted) {
        set((state) => {
          const tasks = state.tasks.filter((t) => t.id !== taskId)
          const activeTaskId = state.activeTaskId === taskId ? null : state.activeTaskId
          return { tasks, activeTaskId }
        })
        if (get().activeTaskId === null) {
          // navigate to home if active task was deleted — handled in component
        }
      }
    } catch {
      // silently ignore
    }
  },

  setActiveTask: (taskId: string | null) => {
    set({ activeTaskId: taskId })
  },

  updateTaskInList: (taskId: string, patch: Partial<TaskListItem>) => {
    set((state) => ({
      tasks: state.tasks.map((t) => (t.id === taskId ? { ...t, ...patch } : t)),
    }))
  },
}))
