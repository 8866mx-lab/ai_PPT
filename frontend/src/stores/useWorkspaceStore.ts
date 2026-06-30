import { create } from 'zustand'
import type {
  AgentEvent,
  EvidenceData,
  Message,
  OutlinePage,
  PlanStep,
  SlideListItem,
  SseEvent,
  TaskDetailData,
  TaskListItem,
  TaskSnapshotData,
  TaskStatus,
  UiStep,
  UploadedFileData,
} from '@/types'
import { parseTaskStage } from '@/types'
import { getEvidence } from '@/services/evidenceService'
import { getFiles } from '@/services/fileService'
import { getMessages } from '@/services/messageService'
import { getOutline } from '@/services/outlineService'
import { continueGeneration } from '@/services/workflowService'
import { shouldAutoResumeGeneration } from '@/utils/autoResumeGeneration'
import { getPlanSteps } from '@/services/planStepService'
import { getSlides } from '@/services/slideService'
import { getTaskEvents, getTaskSnapshot } from '@/services/snapshotService'
import { getTask } from '@/services/taskService'
import type { WorkflowStreamEvent } from '@/services/streamService'
import { derivePageStatuses } from '@/utils/pageStatus'
import { mergeTaskDetail } from '@/utils/snapshotMapper'
import { shouldApplyEvent } from '@/utils/workflowEventUtils'
import {
  clarifyTraceElapsedFromEvent,
  clarifyTraceFromEvent,
  latestClarifyTraceFromEvents,
} from '@/utils/clarifyTraceStream'
import {
  streamMessageFromSnapshot,
  streamMessageFromWorkflowEvent,
} from '@/utils/streamMessage'
import {
  createArtifactRefreshScheduler,
  workflowArtifactsEqual,
} from '@/utils/workflowArtifactRefresh'
import type { ClarificationTraceEvent } from '@/types/workflow'

let artifactRefreshScheduler: ReturnType<typeof createArtifactRefreshScheduler> | null = null
const autoResumeRequested = new Set<string>()

function getArtifactRefreshScheduler(refreshFn: (taskId: string) => Promise<void>) {
  if (!artifactRefreshScheduler) {
    artifactRefreshScheduler = createArtifactRefreshScheduler(refreshFn)
  }
  return artifactRefreshScheduler
}

function scheduleWorkflowArtifactsRefresh(taskId: string, options?: { immediate?: boolean }) {
  getArtifactRefreshScheduler(() => useWorkspaceStore.getState().refreshWorkflowArtifacts(taskId)).schedule(
    taskId,
    options
  )
}

let workflowStateRefreshScheduler: ReturnType<typeof createArtifactRefreshScheduler> | null = null

function scheduleWorkflowStateRefresh(taskId: string, options?: { immediate?: boolean }) {
  if (!workflowStateRefreshScheduler) {
    workflowStateRefreshScheduler = createArtifactRefreshScheduler(async (id) => {
      const store = useWorkspaceStore.getState()
      await Promise.all([store.refreshSnapshot(id), store.refreshWorkflowArtifacts(id)])
    })
  }
  workflowStateRefreshScheduler.schedule(taskId, options)
}

interface WorkspaceStore {
  taskDetail: TaskDetailData | null
  snapshot: TaskSnapshotData | null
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
  workflowEvents: AgentEvent[]
  lastEventSequence: number
  streamConnected: boolean
  streamReconnecting: boolean
  submittingAction: string | null
  pageStatuses: Record<number, import('@/types').PageStatus>
  clarifyTraceStream: ClarificationTraceEvent[]
  clarifyTraceElapsedMs: number | null
  clarifyError: string | null
  streamTaskId: string | null
  workspaceLoadSeq: number
  workspaceLoadError: string | null

  loadWorkspace: (taskId: string) => Promise<void>
  hydrateWorkflow: (taskId: string) => Promise<void>
  refreshSnapshot: (taskId: string) => Promise<void>
  refreshWorkflowArtifacts: (taskId: string) => Promise<void>
  applySnapshot: (snapshot: TaskSnapshotData, onTaskUpdate?: TaskPatchCallback) => void
  ingestWorkflowEvent: (event: AgentEvent, onTaskUpdate?: TaskPatchCallback) => void
  refreshSlides: (taskId: string) => Promise<void>
  handleStreamEvent: (
    taskId: string,
    event: SseEvent | WorkflowStreamEvent,
    onTaskUpdate?: TaskPatchCallback
  ) => void
  setStreamConnected: (connected: boolean) => void
  setStreamReconnecting: (reconnecting: boolean) => void
  setSubmittingAction: (action: string | null) => void
  clearClarifyError: () => void
  reset: () => void
}

type TaskPatchCallback = (task: Partial<TaskListItem> & { id: string }) => void

function recomputePageStatuses(
  snapshot: TaskSnapshotData | null,
  slides: SlideListItem[],
  slideTotal: number,
  currentSlideIndex: number | null,
  pageCount: number
): Record<number, import('@/types').PageStatus> {
  return derivePageStatuses(snapshot, slides, slideTotal || pageCount, currentSlideIndex)
}

export const useWorkspaceStore = create<WorkspaceStore>((set, get) => ({
  taskDetail: null,
  snapshot: null,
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
  workflowEvents: [],
  lastEventSequence: 0,
  streamConnected: false,
  streamReconnecting: false,
  submittingAction: null,
  pageStatuses: {},
  clarifyTraceStream: [],
  clarifyTraceElapsedMs: null,
  clarifyError: null,
  streamTaskId: null,
  workspaceLoadSeq: 0,
  workspaceLoadError: null,

  reset: () => {
    artifactRefreshScheduler?.cancel()
    workflowStateRefreshScheduler?.cancel()
    autoResumeRequested.clear()
    set({
      taskDetail: null,
      snapshot: null,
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
      workflowEvents: [],
      lastEventSequence: 0,
      streamConnected: false,
      streamReconnecting: false,
      submittingAction: null,
      pageStatuses: {},
      clarifyTraceStream: [],
      clarifyTraceElapsedMs: null,
      clarifyError: null,
      streamTaskId: null,
      workspaceLoadSeq: 0,
      workspaceLoadError: null,
    })
  },

  clearClarifyError: () => set({ clarifyError: null }),

  setStreamConnected: (connected) => set({ streamConnected: connected, streamReconnecting: !connected ? get().streamReconnecting : false }),
  setStreamReconnecting: (reconnecting) => set({ streamReconnecting: reconnecting }),
  setSubmittingAction: (action) => set({ submittingAction: action }),

  applySnapshot: (snapshot, onTaskUpdate) => {
    set((state) => {
      if (state.snapshot && state.snapshot.revision && snapshot.revision < state.snapshot.revision) {
        return state
      }
      const taskDetail = mergeTaskDetail(state.taskDetail, snapshot)
      const pageStatuses = recomputePageStatuses(
        snapshot,
        state.slides,
        state.slideTotal,
        state.currentSlideIndex,
        taskDetail?.page_count ?? 0
      )
      if (taskDetail && onTaskUpdate) {
        onTaskUpdate({
          id: snapshot.task_id,
          status: snapshot.status as TaskStatus,
          current_stage: parseTaskStage(snapshot.current_stage),
          ui_step: snapshot.ui_step as UiStep,
        })
      }
      if (snapshot.stage_progress?.awaiting_outline_confirm && get().outlinePages.length === 0) {
        scheduleWorkflowArtifactsRefresh(snapshot.task_id, { immediate: true })
      }
      return { snapshot, taskDetail, pageStatuses }
    })
  },

  ingestWorkflowEvent: (event, onTaskUpdate) => {
    const { lastEventSequence, streamTaskId } = get()
    if (streamTaskId && event.taskId !== streamTaskId) return
    if (!shouldApplyEvent(event.sequence, lastEventSequence)) return

    set((state) => {
      const exists = state.workflowEvents.some((e) => e.sequence === event.sequence)
      if (exists) return state

      const workflowEvents = [...state.workflowEvents, event].sort((a, b) => a.sequence - b.sequence)
      const streamMessage = streamMessageFromWorkflowEvent(event, state.streamMessage)

      let clarifyTraceStream = state.clarifyTraceStream
      let clarifyTraceElapsedMs = state.clarifyTraceElapsedMs
      let clarifyError = state.clarifyError
      const traceChunk = clarifyTraceFromEvent(event)
      if (traceChunk?.length) {
        clarifyTraceStream = traceChunk
        const elapsed = clarifyTraceElapsedFromEvent(event)
        if (elapsed != null) clarifyTraceElapsedMs = elapsed
      }
      if (event.type === 'clarify.error') {
        clarifyError = String(event.publicPayload?.message || '系统异常，请重试')
      }

      if (event.type === 'stage.failed') {
        return {
          ...state,
          workflowEvents,
          lastEventSequence: event.sequence,
          clarifyTraceStream,
          clarifyTraceElapsedMs,
          clarifyError,
        }
      }

      const nextState: Partial<typeof state> = {
        workflowEvents,
        lastEventSequence: event.sequence,
        clarifyTraceStream,
        clarifyTraceElapsedMs,
        clarifyError,
      }
      if (streamMessage !== state.streamMessage) {
        nextState.streamMessage = streamMessage
      }
      return { ...state, ...nextState }
    })

    if (
      event.type === 'stage.started' ||
      event.type === 'clarify.trace' ||
      event.type === 'artifact.created' ||
      event.type === 'stage.completed' ||
      event.type === 'stage.failed' ||
      event.type === 'confirmation.required'
    ) {
      const taskId = event.taskId
      if (event.type === 'artifact.created' || event.type === 'stage.completed') {
        void get().refreshSlides(taskId)
      }
      scheduleWorkflowStateRefresh(taskId, { immediate: true })
    }
    if (event.type === 'agent.plan') {
      scheduleWorkflowStateRefresh(event.taskId, { immediate: true })
    }
    if (event.type === 'agent.plan.step') {
      scheduleWorkflowStateRefresh(event.taskId)
    }
    if (event.type === 'agent.presentation') {
      const action = event.publicPayload?.action
      if (action === 'outline_ready') {
        scheduleWorkflowStateRefresh(event.taskId, { immediate: true })
      }
    }
    if (onTaskUpdate && event.stage) {
      onTaskUpdate({
        id: event.taskId,
        current_stage: parseTaskStage(event.stage),
      })
    }
  },

  hydrateWorkflow: async (taskId) => {
    const [snapRes, eventsRes] = await Promise.all([
      getTaskSnapshot(taskId),
      getTaskEvents(taskId, 0),
    ])
    if (snapRes.code === 200 && snapRes.data.snapshot) {
      get().applySnapshot(snapRes.data.snapshot)
    }
    if (eventsRes.code === 200) {
      const items = eventsRes.data.items ?? []
      const workflowEvents = [...items].sort((a, b) => a.sequence - b.sequence)
      const lastSeq = workflowEvents.length
        ? workflowEvents[workflowEvents.length - 1].sequence
        : 0
      const { trace, elapsedMs } = latestClarifyTraceFromEvents(items)
      set({
        workflowEvents,
        lastEventSequence: Math.max(lastSeq, eventsRes.data.lastSequence ?? lastSeq),
        clarifyTraceStream: trace,
        clarifyTraceElapsedMs: elapsedMs ?? null,
      })
    }
  },

  refreshSnapshot: async (taskId) => {
    if (get().streamTaskId && get().streamTaskId !== taskId) return

    const snapRes = await getTaskSnapshot(taskId)
    if (snapRes.code !== 200 || !snapRes.data.snapshot) return

    const snapshot = snapRes.data.snapshot
    get().applySnapshot(snapshot)
    const nextMessage = streamMessageFromSnapshot(snapshot)
    if (nextMessage) {
      set((state) =>
        state.streamMessage === nextMessage ? state : { streamMessage: nextMessage }
      )
    }
  },

  refreshWorkflowArtifacts: async (taskId) => {
    if (get().streamTaskId && get().streamTaskId !== taskId) return

    const [planRes, evRes, outlineRes] = await Promise.all([
      getPlanSteps(taskId),
      getEvidence(taskId),
      getOutline(taskId),
    ])
    const next = {
      planSteps: planRes.code === 200 ? planRes.data.items : get().planSteps,
      evidence: evRes.code === 200 ? evRes.data : get().evidence,
      outlinePages: outlineRes.code === 200 ? outlineRes.data.pages : get().outlinePages,
    }
    set((state) => {
      if (workflowArtifactsEqual(state, next)) return state
      return next
    })
  },

  loadWorkspace: async (taskId: string) => {
    const prevTaskId = get().streamTaskId
    const isTaskSwitch = prevTaskId !== taskId
    const seq = get().workspaceLoadSeq + 1

    set((state) => ({
      workspaceLoadSeq: seq,
      loading: isTaskSwitch || state.messages.length === 0,
      workspaceLoadError: null,
      clarifyError: null,
      streamTaskId: taskId,
      ...(isTaskSwitch
        ? {
            streamMessage: '',
            workflowEvents: [],
            lastEventSequence: 0,
            clarifyTraceStream: [],
            clarifyTraceElapsedMs: null,
            messages: [],
            planSteps: [],
            evidence: null,
            outlinePages: [],
            slides: [],
            slideTotal: 0,
            pageStatuses: {},
            taskDetail: null,
            snapshot: null,
          }
        : {}),
    }))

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
      const slides = slidesRes.code === 200 ? slidesRes.data.items : []
      const slideTotal = slidesRes.code === 200 ? slidesRes.data.total : 0
      const currentSlideIndex =
        taskRes.code === 200 ? taskRes.data.current_slide_index : null

      await get().hydrateWorkflow(taskId)
      const snapshot = get().snapshot
      const streamMessage = streamMessageFromSnapshot(snapshot)

      if (get().workspaceLoadSeq !== seq || get().streamTaskId !== taskId) return

      set({
        taskDetail,
        messages: msgRes.code === 200 ? msgRes.data.items : [],
        planSteps: planRes.code === 200 ? planRes.data.items : [],
        evidence: evRes.code === 200 ? evRes.data : null,
        outlinePages: outlineRes.code === 200 ? outlineRes.data.pages : [],
        slides,
        slideTotal,
        uploadedFiles: filesRes.code === 200 ? filesRes.data.items : [],
        currentSlideIndex,
        streamMessage,
        pageStatuses: recomputePageStatuses(
          snapshot,
          slides,
          slideTotal,
          currentSlideIndex,
          taskDetail?.page_count ?? 0
        ),
        loading: false,
        workspaceLoadError: null,
      })

      // Silent auto-resume: only clarification + outline need user confirm; slides proceed automatically.
      if (shouldAutoResumeGeneration(snapshot, slides.length) && !autoResumeRequested.has(taskId)) {
        autoResumeRequested.add(taskId)
        void continueGeneration(taskId).catch(() => {
          autoResumeRequested.delete(taskId)
        })
      }
    } catch {
      if (get().workspaceLoadSeq !== seq || get().streamTaskId !== taskId) return
      set({ loading: false, workspaceLoadError: '工作区加载失败，请检查后端是否已启动' })
    }
  },

  refreshSlides: async (taskId: string) => {
    const slidesRes = await getSlides(taskId)
    if (slidesRes.code === 200) {
      set((state) => ({
        slides: slidesRes.data.items,
        slideTotal: slidesRes.data.total,
        pageStatuses: recomputePageStatuses(
          state.snapshot,
          slidesRes.data.items,
          slidesRes.data.total,
          state.currentSlideIndex,
          state.taskDetail?.page_count ?? 0
        ),
      }))
    }
  },

  handleStreamEvent: (taskId, event, onTaskUpdate) => {
    if (get().streamTaskId && get().streamTaskId !== taskId) return

    if (event.event === 'task.snapshot') {
      const data = event.data as { snapshot: TaskSnapshotData }
      if (data.snapshot) {
        get().applySnapshot(data.snapshot, onTaskUpdate)
        const nextMessage = streamMessageFromSnapshot(data.snapshot)
        set((state) =>
          state.streamMessage === nextMessage ? state : { streamMessage: nextMessage }
        )
      }
      return
    }

    if (event.event === 'workflow') {
      get().ingestWorkflowEvent(event.data as AgentEvent, onTaskUpdate)
      return
    }

    const legacy = event as SseEvent
    if (legacy.event === 'status') {
      const data = legacy.data
      if ('status' in data && 'ui_step' in data) {
        const statusData = data
        set((state) => {
          const taskDetail = state.taskDetail
            ? {
                ...state.taskDetail,
                status: statusData.status as TaskStatus,
                ui_step: statusData.ui_step as UiStep,
                current_stage: statusData.current_stage
                  ? parseTaskStage(statusData.current_stage)
                  : state.taskDetail.current_stage,
              }
            : null
          if (taskDetail && onTaskUpdate) {
            onTaskUpdate({
              id: taskId,
              status: statusData.status as TaskStatus,
              ui_step: statusData.ui_step as UiStep,
              current_stage: statusData.current_stage
                ? parseTaskStage(statusData.current_stage)
                : undefined,
            })
          }
          const nextMessage = String(statusData.message || '')
          return state.streamMessage === nextMessage
            ? { ...state, taskDetail }
            : { ...state, taskDetail, streamMessage: nextMessage }
        })
        const stage = statusData.current_stage ? parseTaskStage(statusData.current_stage) : null
        if (stage === 'OUTLINE_GENERATED' || String(statusData.message || '').includes('大纲')) {
          scheduleWorkflowArtifactsRefresh(taskId, { immediate: true })
        }
      }
    }

    if (legacy.event === 'plan_step') {
      void getPlanSteps(taskId).then((res) => {
        if (res.code === 200) set({ planSteps: res.data.items })
      })
    }

    if (legacy.event === 'slide_progress') {
      const data = legacy.data as import('@/types').SseSlideProgressData
      if ('index' in data) {
        set((state) => ({
          currentSlideIndex: data.index,
          pageStatuses: recomputePageStatuses(
            state.snapshot,
            state.slides,
            state.slideTotal,
            data.index,
            state.taskDetail?.page_count ?? 0
          ),
        }))
      }
    }

    if (legacy.event === 'slide_ready') {
      if ('index' in legacy.data && onTaskUpdate) {
        onTaskUpdate({ id: taskId, slide_count: legacy.data.index })
      }
      void get().refreshSlides(taskId)
    }

    if (legacy.event === 'agent_error' && 'message' in legacy.data) {
      set({ streamMessage: String(legacy.data.message) })
    }
  },
}))
