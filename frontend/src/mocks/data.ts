import type { EvidenceData, Message, OutlinePage, PlanStep, SlideListItem } from '@/types'

export const DEFAULT_OUTLINE_PAGES: OutlinePage[] = [
  { id: 'outline-1', index: 1, title: '封面：AI Agent 发展史', bullet_points: ['副标题', '讲师信息'], sort_order: 1 },
  { id: 'outline-2', index: 2, title: '什么是 AI Agent？核心概念', bullet_points: ['定义', '核心组件'], sort_order: 2 },
  { id: 'outline-3', index: 3, title: '发展阶段一：规则与脚本时代', bullet_points: ['专家系统', '脚本自动化'], sort_order: 3 },
  { id: 'outline-4', index: 4, title: '发展阶段二：大模型 + 工具调用', bullet_points: ['ReAct', 'Function Calling'], sort_order: 4 },
  { id: 'outline-5', index: 5, title: '发展阶段三：Multi-Agent 协作', bullet_points: ['Planner', 'Executor'], sort_order: 5 },
  { id: 'outline-6', index: 6, title: '主流框架对比：LangChain / AutoGen / CrewAI', bullet_points: ['对比维度'], sort_order: 6 },
  { id: 'outline-7', index: 7, title: '典型应用案例与产品形态', bullet_points: ['案例'], sort_order: 7 },
  { id: 'outline-8', index: 8, title: '总结与趋势展望', bullet_points: ['趋势'], sort_order: 8 },
]

export const DEFAULT_PLAN_STEPS: PlanStep[] = [
  { id: 'step-1', step_index: 1, name: '检索 AI Agent 发展历程与关键里程碑', description: '联网搜索关键里程碑与框架', status: 'done' },
  { id: 'step-2', step_index: 2, name: '整理主流框架与典型应用案例', description: '归纳框架与应用', status: 'done' },
  { id: 'step-3', step_index: 3, name: '生成 8 页课程大纲', description: '整理 8 页结构', status: 'done' },
]

export const DEFAULT_EVIDENCE: EvidenceData = {
  summary_points: [
    { text: '2023 年 AutoGPT 引爆 Agent 概念', source: '博查检索', confidence: 0.9 },
    { text: '2024 年 Planner-Executor 架构成为主流范式', source: '博查检索', confidence: 0.92 },
    { text: '2025 年 Multi-Agent 协作进入生产场景', source: '博查检索', confidence: 0.88 },
  ],
  sources: [
    {
      id: 'ev-001',
      type: 'web_search',
      title: 'AI Agent 发展趋势',
      summary: 'Multi-Agent 协作进入生产场景',
      source_url: 'https://example.com/article',
      file_path: null,
    },
  ],
}

export const DEMO_MESSAGES: Message[] = [
  {
    id: 'msg-001',
    task_id: 'mock-task-001',
    role: 'user',
    content: '帮我做一份 AI Agent 发展史的课件，面向产品经理，8 页左右，风格简洁专业。',
    created_at: '2026-06-07T10:01:00+08:00',
  },
  {
    id: 'msg-002',
    task_id: 'mock-task-001',
    role: 'assistant',
    content: '课件已生成完毕。你可以说「把第 3 页标题改得更通俗」或「第 7 页加一个企业案例」来局部修改。',
    created_at: '2026-06-07T10:35:00+08:00',
  },
]

const SLIDE_HTML_COVER = `<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{margin:0;font-family:system-ui,sans-serif}
.slide-cover{display:grid;grid-template-columns:1fr 200px;height:100vh;background:#fff}
.slide-cover::before{content:'';position:absolute;top:0;left:0;right:0;height:8px;background:linear-gradient(90deg,#1e3a5f,#2563eb)}
.cover-main{padding:10% 8%;display:flex;flex-direction:column;justify-content:center}
h1{font-size:28px;color:#0f172a;margin:0 0 12px}
.subtitle{font-size:15px;color:#64748b}
.cover-side{background:#f1f5f9;border-left:1px solid #e2e8f0;padding:12% 6%;font-size:12px;color:#64748b}
</style></head><body>
<section class="slide-cover">
  <div class="cover-main">
    <h1>AI Agent 发展史：从规则系统到 Multi-Agent 协作</h1>
    <p class="subtitle">面向产品经理的技术通识课件</p>
  </div>
  <div class="cover-side"><h5>课件信息</h5><p>讲师：示例用户<br/>日期：2026 年 6 月</p></div>
</section></body></html>`

const SLIDE_HTML_CONTENT = (title: string, body: string) =>
  `<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{margin:0;font-family:system-ui,sans-serif}
.slide{background:linear-gradient(135deg,#1e1b4b,#312e81);height:100vh;color:#fff;padding:8% 10%;display:flex;flex-direction:column;justify-content:center}
h2{font-size:28px;margin:0 0 12px}
p{font-size:16px;opacity:.9;line-height:1.55}
</style></head><body>
<section class="slide"><h2>${title}</h2><p>${body}</p></section></body></html>`

export function buildSlideItems(taskId: string, count = 8): SlideListItem[] {
  const titles = DEFAULT_OUTLINE_PAGES.map((p) => p.title)
  const bodies = [
    '',
    '能感知环境、制定计划、调用工具并完成目标的智能体系统，核心由 LLM + 规划 + 执行 + 校验组成。',
    '基于规则引擎与脚本的早期自动化方案，依赖人工编写逻辑。',
    '大模型结合工具调用，ReAct 与 Function Calling 成为主流。',
    'Planner 规划、Executor 执行、Verifier 校验——多角色分工提升任务可靠性。',
    'LangChain、AutoGen、CrewAI 等框架在编排能力与生态上各有侧重。',
    '客服 Agent、代码 Agent、数据分析 Agent 等产品形态快速落地。',
    'Multi-Agent 协作与垂直场景深化将是下一阶段重点。',
  ]
  return Array.from({ length: count }, (_, i) => {
    const idx = i + 1
    const title = titles[i] ?? `第 ${idx} 页`
    const html =
      idx === 1
        ? SLIDE_HTML_COVER
        : SLIDE_HTML_CONTENT(title.replace(/^封面：/, ''), bodies[i] ?? title)
    return {
      id: `slide-${taskId}-${idx}`,
      index: idx,
      title,
      html_code: html,
      verify_status: 'pass' as const,
      updated_at: '2026-06-07T10:30:00+08:00',
    }
  })
}
