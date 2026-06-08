import type { SseEvent, TaskStatus } from '@/types'
import { DEFAULT_EVIDENCE, DEFAULT_OUTLINE_PAGES, DEFAULT_PLAN_STEPS } from './data'
import { addSlideToRuntime } from './slides'
import { findTask, patchTask } from './tasks'
import { generateMessageId, getRuntime, nowIso, statusToUiStep } from './store'

type StreamListener = (event: SseEvent) => void

const listeners = new Map<string, Set<StreamListener>>()
const activeFlows = new Map<string, ReturnType<typeof setTimeout>[]>()

function emit(taskId: string, event: SseEvent): void {
  const set = listeners.get(taskId)
  if (!set) return
  set.forEach((fn) => fn(event))
}

function clearFlow(taskId: string): void {
  const timers = activeFlows.get(taskId) ?? []
  timers.forEach(clearTimeout)
  activeFlows.delete(taskId)
}

function schedule(taskId: string, fn: () => void, delay: number): void {
  const timer = setTimeout(fn, delay)
  const list = activeFlows.get(taskId) ?? []
  list.push(timer)
  activeFlows.set(taskId, list)
}

export function subscribeTaskStream(taskId: string, listener: StreamListener): () => void {
  if (!listeners.has(taskId)) listeners.set(taskId, new Set())
  listeners.get(taskId)!.add(listener)
  return () => {
    listeners.get(taskId)?.delete(listener)
  }
}

function emitStatus(taskId: string, status: TaskStatus, message: string): void {
  const ui_step = statusToUiStep(status)
  patchTask(taskId, { status, ui_step })
  emit(taskId, { event: 'status', data: { status, ui_step, message } })
}

export function startAgentFlow(taskId: string, userContent: string): void {
  const runtime = getRuntime(taskId)
  if (runtime.agentRunning) return
  runtime.agentRunning = true
  clearFlow(taskId)

  const task = findTask(taskId)
  if (!task) return

  let delay = 400

  const steps: Array<{ status: TaskStatus; message: string; after?: () => void }> = [
    {
      status: 'understanding',
      message: '正在理解任务需求',
      after: () => {
        runtime.messages.push({
          id: generateMessageId(),
          task_id: taskId,
          role: 'assistant',
          content: '已识别为课程讲义场景，受众是否面向产品经理？',
          created_at: nowIso(),
        })
      },
    },
    { status: 'clarifying', message: '正在澄清需求细节' },
    {
      status: 'planning',
      message: '正在规划任务步骤',
      after: () => {
        runtime.planSteps = DEFAULT_PLAN_STEPS.map((s, i) => ({
          ...s,
          status: i < 2 ? 'done' : 'running',
        }))
        DEFAULT_PLAN_STEPS.forEach((s, i) => {
          schedule(
            taskId,
            () => {
              emit(taskId, {
                event: 'plan_step',
                data: { step_index: s.step_index, name: s.name, status: 'done' },
              })
              if (runtime.planSteps[i]) runtime.planSteps[i].status = 'done'
            },
            200 + i * 300
          )
        })
      },
    },
    { status: 'collecting', message: '正在联网检索素材' },
    {
      status: 'summarizing',
      message: '正在归纳证据要点',
      after: () => {
        runtime.evidence = {
          summary_points: [...DEFAULT_EVIDENCE.summary_points],
          sources: [...DEFAULT_EVIDENCE.sources],
        }
      },
    },
    {
      status: 'outlining',
      message: '正在生成大纲',
      after: () => {
        runtime.outlinePages = DEFAULT_OUTLINE_PAGES.map((p) => ({
          ...p,
          bullet_points: [...p.bullet_points],
        }))
        patchTask(taskId, {
          title: userContent.includes('AI Agent') ? 'AI Agent 发展史课件' : task.title,
          scene_type: 'course_lecture',
          page_count: 8,
          style: '简洁专业',
          audience: '产品经理',
        })
      },
    },
    { status: 'awaiting_outline_confirm', message: '大纲已生成，等待确认' },
  ]

  steps.forEach((step) => {
    schedule(
      taskId,
      () => {
        emitStatus(taskId, step.status, step.message)
        step.after?.()
      },
      delay
    )
    delay += 800
  })

  schedule(
    taskId,
    () => {
      runtime.agentRunning = false
    },
    delay
  )
}

export function startSlideGeneration(taskId: string): void {
  const task = findTask(taskId)
  if (!task) return
  const runtime = getRuntime(taskId)
  runtime.slides = []
  clearFlow(taskId)

  const total = task.page_count
  let delay = 500

  runtime.messages.push({
    id: generateMessageId(),
    task_id: taskId,
    role: 'assistant',
    content: `用户于 ${new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })} 确认 ${total} 页大纲，开始逐页生成。`,
    created_at: nowIso(),
  })

  for (let i = 1; i <= total; i++) {
    const index = i
    schedule(
      taskId,
      () => {
        emitStatus(taskId, 'generating_html', `正在生成第 ${index} 页 HTML`)
        patchTask(taskId, { current_slide_index: index })
        emit(taskId, {
          event: 'slide_progress',
          data: { index, total, phase: 'generating_html' },
        })
      },
      delay
    )
    delay += 600

    schedule(
      taskId,
      () => {
        addSlideToRuntime(taskId, index)
        patchTask(taskId, { slide_count: index, current_slide_index: index })
        emit(taskId, {
          event: 'slide_ready',
          data: {
            index,
            verify_status: 'pass',
            preview_url: `/api/tasks/${taskId}/slides/${index}`,
          },
        })
        if (index === total) {
          emitStatus(taskId, 'completed', '全部幻灯片生成完成')
          runtime.messages.push({
            id: generateMessageId(),
            task_id: taskId,
            role: 'assistant',
            content:
              '课件已生成完毕。你可以说「把第 3 页标题改得更通俗」或「第 7 页加一个企业案例」来局部修改。',
            created_at: nowIso(),
          })
        }
      },
      delay
    )
    delay += 500
  }
}
