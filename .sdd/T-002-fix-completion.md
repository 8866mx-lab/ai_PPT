# T-002-fix 完成报告：六阶段 Agent 卡片 + 大纲要点展示

完成时间：2026-06-07

---

## 修复项（对应 test-T-002.md FAIL）

| # | 验收标准 | 修复内容 |
|---|----------|----------|
| 1 | AC #3 六阶段独立 Agent 卡片 | `TaskStream.tsx` 新增 `AGENT_STAGES`（理解→澄清→规划→素材收集→证据归纳→大纲），按 `task.status` 计算 pending/running/done，每张卡片含阶段标签与完成状态标识；消费 `streamMessage` 展示 SSE 阶段消息 |
| 2 | AC #6 大纲行展示 bullet_points | `renderOutlineRow` 在每行页码+标题下渲染 `bullet_points` 子列表 |

---

## 修改的文件

- `frontend/src/components/TaskStream.tsx`
- `frontend/src/components/TaskStream.module.css`

---

## 质量门禁

- `npm run type-check` ✅
- `npm run lint` ✅
- `npm run build` ✅

---

## 验收对照（修复后预期）

| 验收项 | 状态 |
|--------|------|
| AC #3 六阶段卡片 + 完成状态 | ✅ |
| AC #6 大纲 Tree 页码+标题+要点 + 拖拽增删 | ✅ |
| 其余 AC #1/#2/#4/#5/#7/#8 未改动 | ✅ 保持 |
