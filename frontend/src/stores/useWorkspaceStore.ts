import { create } from 'zustand'
import type {
  EvidenceData,
  Message,
  OutlinePage,
  PlanStep,
  SlideListItem,
  SseEvent,
  TaskDetailData,
  TaskListItem,
  TaskStatus,
  UiStep,
  UploadedFileData,
} from '@/types'
import { getEvidence } from '@/services/evidenceService'
import { getFiles } from '@/services/fileService'
import { getMessages } from '@/services/messageService'
import { getOutline } from '@/services/outlineService'
import { getPlanSteps } from '@/services/planStepService'
import { getSlides } from '@/services/slideService'
import { getTask } from '@/services/taskService'

interface WorkspaceStore {
  taskDetail: TaskDetailData | null
  messages: Message[]
  planSteps: PlanStep[]
  evidence: EvidenceData | null
  outlinePages: OutlinePage[]
  slides: SlideListItem[]
  uploadedFiles: UploadedFileData[]
  slideTotal: number
  currentSlideIndex: number | null
  streamMessage: string
  loading: boolean

  loadWorkspace: (taskId: string) => Promise<void>
  refreshSlides: (taskId: string) => Promise<void>
  handleStreamEvent: (taskId: string, event: SseEvent, onTaskUpdate?: (task: Partial<TaskListItem> & { id: string }) => void) => void
  reset: () => void
}

export const useWorkspaceStore = create<WorkspaceStore>((set, get) => ({
  taskDetail: null,
  messages: [],
  planSteps: [],
  evidence: null,
  outlinePages: [],
  slides: [],
  uploadedFiles: [],
  slideTotal: 0,
  currentSlideIndex: null,
  streamMessage: '',
  loading: false,

  reset: () => {
    set({
      taskDetail: null,
      messages: [],
      planSteps: [],
      evidence: null,
      outlinePages: [],
      slides: [],
      uploadedFiles: [],
      slideTotal: 0,
      currentSlideIndex: null,
      streamMessage: '',
      loading: false,
    })
  },

  loadWorkspace: async (taskId: string) => {
    set({ loading: true })
    try {
      const [taskRes, msgRes, planRes, evRes, outlineRes, slidesRes, filesRes] = await Promise.all([
        getTask(taskId),
        getMessages(taskId),
        getPlanSteps(taskId),
        getEvidence(taskId),
        getOutline(taskId),
        getSlides(taskId),
        getFiles(taskId),
      ])

      const taskDetail: TaskDetailData | null = taskRes.code === 200 ? taskRes.data : null

      set({
        taskDetail,
        messages: msgRes.code === 200 ? msgRes.data.items : [],
        planSteps: planRes.code === 200 ? planRes.data.items : [],
        evidence: evRes.code === 200 ? evRes.data : null,
        outlinePages: outlineRes.code === 200 ? outlineRes.data.pages : [],
        slides: slidesRes.code === 200 ? slidesRes.data.items : [],
        slideTotal: slidesRes.code === 200 ? slidesRes.data.total : 0,
        uploadedFiles: filesRes.code === 200 ? filesRes.data.items : [],
        currentSlideIndex: taskRes.code === 200 ? taskRes.data.current_slide_index : null,
        loading: false,
      })
    } catch {
      set({ loading: false })
    }
  },

  refreshSlides: async (taskId: string) => {
    const slidesRes = await getSlides(taskId)
    if (slidesRes.code === 200) {
      set({
        slides: slidesRes.data.items,
        slideTotal: slidesRes.data.total,
      })
    }
  },

  handleStreamEvent: (taskId, event, onTaskUpdate) => {
    if (event.event === 'status') {
      const data = event.data
      if ('status' in data && 'ui_step' in data) {
        const statusData = data
        set((state) => {
          const taskDetail = state.taskDetail
            ? {
                ...state.taskDetail,
                status: statusData.status as TaskStatus,
                ui_step: statusData.ui_step as UiStep,
              }
            : null
          if (taskDetail && onTaskUpdate) {
            onTaskUpdate({
              id: taskId,
              status: statusData.status as TaskStatus,
              ui_step: statusData.ui_step as UiStep,
            })
          }
          return { taskDetail, streamMessage: statusData.message }
        })
        void get().loadWorkspace(taskId)
      }
    }

    if (event.event === 'plan_step') {
      void getPlanSteps(taskId).then((res) => {
        if (res.code === 200) set({ planSteps: res.data.items })
      })
    }

    if (event.event === 'slide_progress') {
      if ('index' in event.data) {
        set({ currentSlideIndex: event.data.index })
      }
    }

    if (event.event === 'slide_ready') {
      if ('index' in event.data && onTaskUpdate) {
        onTaskUpdate({ id: taskId, slide_count: event.data.index })
      }
      void get().refreshSlides(taskId)
    }

    if (event.event === 'agent_error' && 'message' in event.data) {
      set({ streamMessage: String(event.data.message) })
    }
  },
}))

