# 本地开发：启动 / 重启脚本（Windows PowerShell）

项目根目录：`Projects_Repo/1/`

当前本机默认端口（与 `frontend/vite.config.ts`、`backend/.env` 一致）：

| 服务 | 端口 | 说明 |
|------|------|------|
| 后端 | **8099** | `APP_PORT`，Agent / 日常开发 |
| 前端 | **5175** | Vite `strictPort` |
| 代理 | — | `VITE_BACKEND_PROXY_TARGET=http://localhost:8099` |

用户验收环境见 `docs/STARTUP.md`（后端 **8003** + 前端 **5175**）。

## 用法

在 **PowerShell** 中，先进入项目根目录：

```powershell
cd D:\SDD—PPT\SDD_V7_1_2\Projects_Repo\1
```

| 命令 | 作用 |
|------|------|
| `.\scripts\dev\restart-backend.ps1` | 结束占用 8099 的进程并重启后端（新开系统终端窗口） |
| `.\scripts\dev\restart-backend.ps1 -Integrated` | 在当前终端（含 Cursor 集成终端）前台启动后端 |
| `.\scripts\dev\restart-frontend.ps1` | 结束占用 5175 的进程并重启前端 |
| `.\scripts\dev\restart-all.ps1` | 先后端、再前端，一键重启 |
| `.\scripts\dev\stop-all.ps1` | 仅停止前后端（不启动） |

可选参数示例：

```powershell
.\scripts\dev\restart-backend.ps1 -Port 8003
.\scripts\dev\restart-frontend.ps1 -Port 5175 -BackendPort 8003
```

## 手动命令（不用脚本时）

**后端：**

```powershell
cd backend
$env:PYTHONPATH = ".;.."
.\.venv\Scripts\python.exe -m uvicorn src.main:app --host 127.0.0.1 --port 8099
```

**前端：**

```powershell
cd frontend
npm run dev
```

## 验证

```powershell
curl http://127.0.0.1:8099/api/health
```

浏览器：**http://127.0.0.1:5175**

## 注意

- 修改 `frontend/.env` 或 `vite.config.ts` 后需 **重启前端**。
- 修改 `backend/.env` 或澄清提示词后需 **重启后端**。
- 提示词文件：`backend/src/services/pipeline/prompts/clarification.py`（见 `docs/CLARIFY_PROMPTS.md`）。
