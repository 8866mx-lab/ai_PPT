# ai_PPT 原型交接说明

> 阶段 B2 产出 · 非生产前端代码

## 页面清单

| 文件 | 状态 | 说明 |
|------|------|------|
| `index.html` | 总览 | 原型入口，链接全部状态页 |
| `workspace-empty.html` | 空态 | 步骤 ①，对齐用户 Figma |
| `workspace-outlining.html` | 大纲确认 | 步骤 ④，唯一用户门禁 |
| `workspace-generating.html` | 生成中 | 步骤 ⑤，逐页进度 |
| `workspace-completed.html` | 完成态 | 步骤 ⑥，预览/代码双视图 |

## 关键组件清单

| 组件 | 位置 | 生产实现建议 |
|------|------|-------------|
| 左侧会话栏 | 全局 | Ant Design `Layout.Sider` + `List` |
| 顶栏步骤条 | 全局 | 自定义 `Steps`，6 步映射后端 10 阶段 |
| Task Stream 卡片 | 中栏 | 按 `card-label` 类型渲染不同卡片组件 |
| 大纲树 | 中栏卡片 | `Tree` 可拖拽编辑 |
| 确认大纲按钮 | 中栏 | 仅 `awaiting_outline_confirm` 显示 |
| 底部输入栏 | 中栏 | `Input.TextArea` + 附件上传 |
| 幻灯片卡片列表 | 右栏 | 垂直滚动，每页一张卡片 |
| 逐页预览/代码 Tab | 卡片头部 | 每页独立「预览」「代码」切换 |
| 代码编辑器块 | 卡片内 | 深色背景 + HTML 标签 + 「复制」按钮 |
| 高级编辑 + 页码 | 卡片头部右侧 | 如 `1/8` |
| 顶栏操作 | 右栏头部 | 分享 / 放映 / 下载（MVP 下载 disabled） |
| 设置抽屉 | 全局浮层 | Ant Design `Drawer` 480px |
| 浮层按钮 | 右下 | V2 功能，MVP 可隐藏 |

## 交互状态

| 状态 | 文件 | 步骤条 | 中栏 | 右栏 |
|------|------|--------|------|------|
| 空态 | empty | ① | 等待输入 | 等待生成 |
| 大纲确认 | outlining | ④ | 大纲树 + 确认按钮 | 占位提示 |
| 生成中 | generating | ⑤ | 逐页进度 | 当前页预览 |
| 完成 | completed | ⑥ | 可对话修改 | 逐页卡片列表 + 每页预览/代码 |

## Mock 数据结构（对接 API 参考）

```typescript
interface Task {
  id: string;
  title: string;
  scene_type: 'work_report' | 'course_lecture' | 'general';
  status: 'understanding' | 'clarifying' | 'planning' | 'collecting'
    | 'summarizing' | 'outlining' | 'awaiting_outline_confirm'
    | 'slide_planning' | 'asset_matching' | 'generating_html'
    | 'verifying' | 'completed' | 'regenerating' | 'failed';
  page_count: number;
}

interface OutlinePage {
  index: number;
  title: string;
  bullet_points: string[];
}

interface Slide {
  index: number;
  html_code: string;
  verify_status: 'pass' | 'fail' | 'pending';
}
```

## 需要真实 API 的位置

| 功能 | API 端点（待阶段 C 定义） |
|------|------------------------|
| 任务 CRUD | `GET/POST/DELETE /api/tasks` |
| 发送消息 / 启动 Agent | `POST /api/tasks/{id}/messages` |
| 确认大纲 | `POST /api/tasks/{id}/confirm-outline` |
| 获取进度（SSE） | `GET /api/tasks/{id}/stream` |
| 获取幻灯片 | `GET /api/tasks/{id}/slides` |
| 局部重生成 | `POST /api/tasks/{id}/slides/{index}/regenerate` |
| 系统设置 | `GET/PUT /api/settings` |

## 生产必须实现的视觉效果

- 顶栏步骤条 ↔ Task Stream 卡片联动（紫色竖线 + 步骤圈过渡）
- 大纲确认门禁（唯一暂停点）
- 16:9 幻灯片预览比例
- 代码/预览 Tab 切换
- 侧栏当前任务高亮（`--color-bg-active`）

## 仅原型展示效果

- 流程演示按钮（`index.html`）
- 静态 Mock 数据与文案
- 分享/下载按钮 disabled 态
- 浮层 AI 建议按钮（V2）

## 打开方式

`Projects_Repo/1/docs/prototypes/index.html` 是**磁盘路径**，不是网址，不能直接粘到浏览器地址栏。

### 方式一：本地服务器（推荐）

在项目原型目录启动 HTTP 服务后，用浏览器访问：

```text
http://127.0.0.1:8765/index.html
```

PowerShell 示例（需已安装 Node.js）：

```powershell
cd "d:\SDD—PPT\SDD_V7_1_2\Projects_Repo\1\docs\prototypes"
npx --yes http-server -p 8765 -c-1
```

### 方式二：直接打开文件

资源管理器进入上述目录，双击 `index.html`；或在浏览器地址栏粘贴完整路径：

```text
file:///d:/SDD—PPT/SDD_V7_1_2/Projects_Repo/1/docs/prototypes/index.html
```

> 若 `file://` 因路径含特殊字符失败，请改用方式一。

推荐窗口宽度 ≥ 1440px。
