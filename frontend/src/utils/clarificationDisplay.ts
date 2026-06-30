import type {
  BriefSummaryData,
  BriefSummaryFieldValue,
  ClarificationFormData,
  ClarificationTraceEvent,
  RequirementSummaryItem,
  TaskSnapshotData,
} from '@/types/workflow'

export const CORE_BRIEF_LABELS: Record<string, string> = {
  topic: '主题',
  purpose: '用途',
  audience: '受众',
  slideCount: '页数',
  style: '风格',
  contentSource: '内容来源',
  language: '语言',
}

export const SOURCE_LABELS: Record<string, string> = {
  user: '用户提供',
  inferred: '系统推断',
  default: '默认',
  missing: '待确认',
}

export function sourceLabel(source: string): string {
  return SOURCE_LABELS[source] ?? source
}

export function capPriorityQuestions<T>(items: T[], max = 3): T[] {
  return items.slice(0, max)
}

export function priorityQuestionsFromForm(form: ClarificationFormData): ClarificationFormData['questions'] {
  const fromPriority = form.priorityQuestions ?? []
  if (fromPriority.length > 0) {
    return capPriorityQuestions(fromPriority)
  }
  return capPriorityQuestions(form.questions ?? [])
}

export function buildFallbackTrace(
  snapshot: TaskSnapshotData | null,
  summary: RequirementSummaryItem[]
): ClarificationTraceEvent[] {
  const sp = snapshot?.stage_progress ?? {}
  const fromSnapshot = sp.trace_events as ClarificationTraceEvent[] | undefined
  if (fromSnapshot?.length) return fromSnapshot

  const hasTopic = summary.some((s) => s.field === 'topic' && s.value && s.value !== '—')
  return [
    {
      title: '已识别任务类型',
      detail: '这是一个 PPT 生成任务，适合走通用演示文稿流程。',
      status: 'done',
    },
    {
      title: '已提取核心需求',
      detail: hasTopic ? '已识别主题、页数、语言等基础信息。' : '正在整理您的需求描述。',
      status: hasTopic ? 'done' : 'active',
    },
    {
      title: '需要补充关键信息',
      detail: typeof sp.message === 'string' ? sp.message : '请确认以下关键问题后即可继续。',
      status: 'active',
    },
  ]
}

export function briefSummaryFromForm(
  form: ClarificationFormData,
  summary: RequirementSummaryItem[]
): BriefSummaryData | null {
  if (form.briefSummary) return form.briefSummary

  const find = (field: string) => summary.find((s) => s.field === field)
  const toField = (field: string, fallback = ''): BriefSummaryFieldValue => {
    const item = find(field)
    return {
      value: item?.value ?? fallback,
      source: item?.isDefault ? 'default' : item?.value ? 'inferred' : 'missing',
    }
  }

  const slideItem = find('slideCountTarget')
  return {
    topic: toField('topic'),
    purpose: toField('purpose'),
    audience: toField('audience', '通用受众'),
    slideCount: {
      value: slideItem?.value ? Number(slideItem.value) || slideItem.value : 8,
      source: slideItem?.isDefault ? 'default' : 'inferred',
    },
    style: toField('visualStyle', '简洁专业'),
    contentSource: {
      value: find('sourcePolicy')?.value ?? '联网检索 + 用户输入',
      source: 'inferred',
    },
    language: toField('language', 'zh-CN'),
  }
}

export const CORE_BRIEF_KEYS = [
  'topic',
  'purpose',
  'audience',
  'slideCount',
  'style',
  'contentSource',
  'language',
] as const

export type ClarificationSubmitMode = 'manual' | 'auto_timeout' | 'skip_defaults'

export function resolveClarificationSubmitMode(
  stageProgress: Record<string, unknown> | undefined
): ClarificationSubmitMode | 'manual' {
  const raw = stageProgress?.clarification_submit_mode
  if (raw === 'auto_timeout' || raw === 'skip_defaults') return raw
  if (stageProgress?.clarification_skipped) return 'skip_defaults'
  return 'manual'
}

export function clarificationHistoryTitle(mode: ClarificationSubmitMode): string {
  if (mode === 'skip_defaults') return '已使用默认设置继续'
  if (mode === 'auto_timeout') return '已自动采用默认设置'
  return '已确认需求'
}

export function clarificationHistoryNote(mode: ClarificationSubmitMode): string | null {
  if (mode === 'skip_defaults') {
    return '您选择了「全部跳过」或未手动点选，以下为系统默认值，不代表您的主动选择。'
  }
  if (mode === 'auto_timeout') {
    return '倒计时结束未手动提交，系统已按默认/已填内容继续，不代表您的主动点选。'
  }
  return null
}
