# 接口契约

> 前端 Mock 和后端实现的唯一对齐依据。任何变更必须同步更新本文件。

## 通用约定

### 基础路径

- 开发环境：`http://127.0.0.1:8000`
- 所有业务接口前缀：`/api`

### 统一响应格式

**成功：**

```json
{"code": 200, "message": "success", "data": {}}
```

**错误：**

```json
{"code": 400, "message": "参数错误描述", "data": null}
```

**分页：**

```json
{"code": 200, "message": "success", "data": {"items": [], "total": 0, "page": 1, "page_size": 20}}
```

### HTTP 状态码

| 状态码 | 含义 |
|--------|------|
| 200 | 成功 |
| 400 | 参数错误 |
| 404 | 资源不存在 |
| 409 | 状态冲突（如大纲已确认后重复确认） |
| 422 | 业务校验失败 |
| 500 | 服务器内部错误 |

### 公共枚举

**TaskStatus：** `created` | `understanding` | `clarifying` | `planning` | `collecting` | `summarizing` | `outlining` | `awaiting_outline_confirm` | `slide_planning` | `asset_matching` | `generating_html` | `verifying` | `completed` | `regenerating` | `failed`

**SceneType：** `work_report` | `course_lecture` | `general`

**MessageRole：** `user` | `assistant` | `system`

**VerifyStatus：** `pass` | `fail` | `pending`

**PlanStepStatus：** `pending` | `running` | `done` | `failed`

**EvidenceType：** `web_search` | `file_parse`

**LLMProvider：** `bailian` | `openai` | `deepseek`

**ImageProvider：** `doubao` | `bailian`

### UI 步骤映射（6 步）

| ui_step | 包含 status |
|---------|-------------|
| 1 | understanding, clarifying |
| 2 | planning |
| 3 | collecting, summarizing |
| 4 | outlining, awaiting_outline_confirm |
| 5 | slide_planning, asset_matching, generating_html, verifying, regenerating |
| 6 | completed |

---

## 接口清单

### GET /api/health

**说明：** 健康检查，基础设施验收用。

**响应（成功 200）：**

```json
{"code": 200, "message": "success", "data": {"status": "ok", "version": "0.1.0"}}
```

---

### GET /api/tasks

**说明：** 获取任务列表（左侧会话栏）。

**查询参数：**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| keyword | string | 否 | 按标题模糊搜索 |
| page | int | 否 | 默认 1 |
| page_size | int | 否 | 默认 50 |

**响应（成功 200）：**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "items": [
      {
        "id": "550e8400-e29b-41d4-a716-446655440000",
        "title": "AI Agent 发展史课件",
        "scene_type": "course_lecture",
        "status": "completed",
        "ui_step": 6,
        "page_count": 8,
        "slide_count": 8,
        "created_at": "2026-06-07T10:00:00+08:00",
        "updated_at": "2026-06-07T10:35:00+08:00"
      }
    ],
    "total": 1,
    "page": 1,
    "page_size": 50
  }
}
```

---

### POST /api/tasks

**说明：** 新建任务。

**请求体：**

```json
{"title": "未命名任务"}
```

**响应（成功 200）：**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "title": "未命名任务",
    "scene_type": "general",
    "status": "created",
    "ui_step": 1,
    "page_count": 10,
    "style": "",
    "audience": "",
    "created_at": "2026-06-07T10:00:00+08:00",
    "updated_at": "2026-06-07T10:00:00+08:00"
  }
}
```

---

### GET /api/tasks/{task_id}

**说明：** 获取任务详情（工作区初始化）。

**响应（成功 200）：**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "title": "AI Agent 发展史课件",
    "scene_type": "course_lecture",
    "status": "awaiting_outline_confirm",
    "ui_step": 4,
    "page_count": 8,
    "style": "简洁专业",
    "audience": "产品经理",
    "current_slide_index": null,
    "created_at": "2026-06-07T10:00:00+08:00",
    "updated_at": "2026-06-07T10:20:00+08:00"
  }
}
```

**响应（失败 404）：**

```json
{"code": 404, "message": "任务不存在", "data": null}
```

---

### DELETE /api/tasks/{task_id}

**说明：** 删除任务及关联数据。

**响应（成功 200）：**

```json
{"code": 200, "message": "success", "data": {"deleted": true}}
```

---

### GET /api/tasks/{task_id}/messages

**说明：** 获取对话历史（Task Stream）。

**响应（成功 200）：**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "items": [
      {
        "id": "msg-001",
        "task_id": "550e8400-e29b-41d4-a716-446655440000",
        "role": "user",
        "content": "帮我做一份 AI Agent 发展史的课件，8 页",
        "created_at": "2026-06-07T10:01:00+08:00"
      },
      {
        "id": "msg-002",
        "task_id": "550e8400-e29b-41d4-a716-446655440000",
        "role": "assistant",
        "content": "已识别为课程讲义场景，受众是否面向产品经理？",
        "created_at": "2026-06-07T10:01:05+08:00"
      }
    ]
  }
}
```

---

### POST /api/tasks/{task_id}/messages

**说明：** 发送用户消息，触发 Agent 流程（理解/澄清/修改）。

**请求体：**

```json
{"content": "受众是产品经理，风格简洁专业"}
```

**响应（成功 200）：**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "message": {
      "id": "msg-003",
      "role": "user",
      "content": "受众是产品经理，风格简洁专业",
      "created_at": "2026-06-07T10:02:00+08:00"
    },
    "task_status": "planning",
    "ui_step": 2
  }
}
```

**响应（失败 409）：**

```json
{"code": 409, "message": "任务正在生成中，请稍后再发送", "data": null}
```

---

### GET /api/tasks/{task_id}/files

**说明：** 获取任务已上传文件列表（Task Stream 输入区文件标签）。

**响应（成功 200）：**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "items": [
      {
        "id": "file-001",
        "task_id": "550e8400-e29b-41d4-a716-446655440000",
        "filename": "参考资料.pdf",
        "mime_type": "application/pdf",
        "size_bytes": 102400,
        "file_path": "uploads/550e8400-e29b-41d4-a716-446655440000/参考资料.pdf",
        "created_at": "2026-06-07T10:03:00+08:00"
      }
    ]
  }
}
```

---

### POST /api/tasks/{task_id}/files

**说明：** 上传参考文件（multipart/form-data）。

**请求体：**

| 字段 | 类型 | 必填 |
|------|------|------|
| file | file | 是 |

**响应（成功 200）：**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "id": "file-001",
    "task_id": "550e8400-e29b-41d4-a716-446655440000",
    "filename": "参考资料.pdf",
    "mime_type": "application/pdf",
    "size_bytes": 102400,
    "file_path": "uploads/550e8400-e29b-41d4-a716-446655440000/参考资料.pdf",
    "created_at": "2026-06-07T10:03:00+08:00"
  }
}
```

**响应（失败 400）：**

```json
{"code": 400, "message": "不支持的文件类型", "data": null}
```

---

### GET /api/tasks/{task_id}/stream

**说明：** SSE 推送 Agent 进度与阶段卡片。

**响应：** `text/event-stream`

**事件类型 `status`：**

```json
{
  "event": "status",
  "data": {
    "status": "collecting",
    "ui_step": 3,
    "message": "正在联网检索素材"
  }
}
```

**事件类型 `plan_step`：**

```json
{
  "event": "plan_step",
  "data": {
    "step_index": 2,
    "name": "整理证据归纳",
    "status": "running"
  }
}
```

**事件类型 `slide_progress`：**

```json
{
  "event": "slide_progress",
  "data": {
    "index": 5,
    "total": 8,
    "phase": "generating_html"
  }
}
```

**事件类型 `slide_ready`：**

```json
{
  "event": "slide_ready",
  "data": {
    "index": 5,
    "verify_status": "pass",
    "preview_url": "/api/tasks/550e8400-e29b-41d4-a716-446655440000/slides/5"
  }
}
```

**事件类型 `error`：**

```json
{
  "event": "error",
  "data": {
    "code": 500,
    "message": "HTML 生成失败，正在重试"
  }
}
```

---

### GET /api/tasks/{task_id}/plan-steps

**说明：** 获取 Planner 任务计划清单。

**响应（成功 200）：**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "items": [
      {
        "id": "step-1",
        "step_index": 1,
        "name": "检索 AI Agent 发展历程",
        "description": "联网搜索关键里程碑与框架",
        "status": "done"
      },
      {
        "id": "step-2",
        "step_index": 2,
        "name": "生成课程大纲",
        "description": "整理 8 页结构",
        "status": "running"
      }
    ]
  }
}
```

---

### GET /api/tasks/{task_id}/evidence

**说明：** 获取证据归纳与素材来源。

**响应（成功 200）：**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "summary_points": [
      {"text": "2024 年 Planner-Executor 成为主流范式", "source": "博查检索", "confidence": 0.92}
    ],
    "sources": [
      {
        "id": "ev-001",
        "type": "web_search",
        "title": "AI Agent 发展趋势",
        "summary": "Multi-Agent 协作进入生产场景",
        "source_url": "https://example.com/article",
        "file_path": null
      }
    ]
  }
}
```

---

### GET /api/tasks/{task_id}/outline

**说明：** 获取大纲页面结构。

**响应（成功 200）：**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "pages": [
      {
        "id": "outline-1",
        "index": 1,
        "title": "封面：AI Agent 发展史",
        "bullet_points": ["副标题", "讲师信息"],
        "sort_order": 1
      },
      {
        "id": "outline-2",
        "index": 2,
        "title": "什么是 AI Agent",
        "bullet_points": ["定义", "核心组件"],
        "sort_order": 2
      }
    ]
  }
}
```

---

### PUT /api/tasks/{task_id}/outline

**说明：** 编辑大纲（拖拽排序、增删改）。

**请求体：**

```json
{
  "pages": [
    {
      "id": "outline-1",
      "index": 1,
      "title": "封面：AI Agent 发展史",
      "bullet_points": ["副标题"],
      "sort_order": 1
    }
  ]
}
```

**响应（成功 200）：**

```json
{"code": 200, "message": "success", "data": {"updated": true}}
```

**响应（失败 409）：**

```json
{"code": 409, "message": "大纲已确认，不可编辑", "data": null}
```

---

### POST /api/tasks/{task_id}/outline/confirm

**说明：** 确认大纲，触发逐页生成（唯一用户门禁）。

**响应（成功 200）：**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "status": "slide_planning",
    "ui_step": 5,
    "confirmed_at": "2026-06-07T10:25:00+08:00"
  }
}
```

**响应（失败 422）：**

```json
{"code": 422, "message": "大纲为空，无法确认", "data": null}
```

---

### GET /api/tasks/{task_id}/slides

**说明：** 获取全部幻灯片（右栏卡片列表）。

**响应（成功 200）：**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "items": [
      {
        "id": "slide-1",
        "index": 1,
        "title": "封面：AI Agent 发展史",
        "html_code": "<section class=\"slide\">...</section>",
        "verify_status": "pass",
        "updated_at": "2026-06-07T10:30:00+08:00"
      }
    ],
    "total": 8
  }
}
```

---

### GET /api/tasks/{task_id}/slides/{index}

**说明：** 获取单页幻灯片详情。

**响应（成功 200）：**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "id": "slide-1",
    "task_id": "550e8400-e29b-41d4-a716-446655440000",
    "index": 1,
    "title": "封面：AI Agent 发展史",
    "html_code": "<section class=\"slide slide-cover\">...</section>",
    "slide_plan": {
      "layout_type": "cover",
      "content_blocks": [{"type": "title", "text": "AI Agent 发展史"}],
      "visual_hints": ["学术风格封面"]
    },
    "assets": {
      "images": [],
      "chart_config": null,
      "matched_files": []
    },
    "verify_status": "pass",
    "created_at": "2026-06-07T10:30:00+08:00",
    "updated_at": "2026-06-07T10:30:00+08:00"
  }
}
```

---

### POST /api/tasks/{task_id}/slides/{index}/regenerate

**说明：** 局部重生成指定页（Slide 逐页 → 配图 → HTML → Verifier）。

**请求体：**

```json
{"instruction": "把标题改得更通俗一些"}
```

**响应（成功 200）：**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "index": 3,
    "status": "regenerating",
    "ui_step": 5
  }
}
```

---

### GET /api/settings

**说明：** 获取系统配置（API Key 脱敏）。

**响应（成功 200）：**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "llm_provider": "bailian",
    "llm_base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "llm_model": "qwen-max",
    "llm_api_key_set": true,
    "image_provider": "doubao",
    "image_model": "doubao-image-v1",
    "image_api_key_set": true,
    "search_api_key_set": true
  }
}
```

---

### PUT /api/settings

**说明：** 保存系统配置。

**请求体：**

```json
{
  "llm_provider": "bailian",
  "llm_base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
  "llm_model": "qwen-max",
  "llm_api_key": "sk-xxx",
  "image_provider": "doubao",
  "image_model": "doubao-image-v1",
  "image_api_key": "xxx",
  "search_api_key": "xxx"
}
```

**响应（成功 200）：**

```json
{"code": 200, "message": "success", "data": {"saved": true}}
```

---

### POST /api/settings/test

**说明：** 测试外部服务连通性。

**请求体：**

```json
{"targets": ["llm", "image", "search"]}
```

**响应（成功 200）：**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "llm": {"ok": true, "message": "连接成功"},
    "image": {"ok": true, "message": "连接成功"},
    "search": {"ok": false, "message": "API Key 无效"}
  }
}
```
