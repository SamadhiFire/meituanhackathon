# 美团 AI 助手 Hackathon Demo

这是一个本地生活多人出游 / 聚餐安排 Agent Demo。项目需要在本地同时启动后端和前端：

- 后端：FastAPI，默认端口 `8010`
- 前端：Next.js App Router，默认端口 `3000`
- 大模型：阿里千问 DashScope OpenAI 兼容接口
- Mock 数据：`backend/mock_data_extreme`

## 本地准备

后端依赖：

```powershell
pip install -r backend\requirements.txt
```

前端依赖：

```powershell
cd frontend
npm.cmd install
```

## 配置后端 API Key

后端启动前需要配置大模型 API Key。复制示例配置：

```powershell
Copy-Item backend\.env.example backend\.env
```

然后编辑 `backend/.env`，填入你的千问 API Key：

```env
QWEN_API_KEY=your_qwen_api_key_here
QWEN_MODEL=qwen-plus
QWEN_CHAT_COMPLETIONS_URL=https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions
QWEN_ROUTE_ENABLED=true
QWEN_EXTRACTION_ENABLED=true
QWEN_EXPLANATION_ENABLED=true
```

当前项目使用的是千问的 OpenAI 兼容接口。`QWEN_API_KEY` 也可以替换为 `DASHSCOPE_API_KEY`，代码会自动读取这两个变量中的可用值。真实密钥只放在本地 `backend/.env`，该文件已被 `.gitignore` 忽略，不要提交到仓库。

## 启动后端

在项目根目录运行：

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8010 --app-dir backend
```

健康检查：

- `GET http://127.0.0.1:8010/api/health`
- `GET http://127.0.0.1:8010/api/health/llm`

如果 `api/health/llm` 返回 `missing_api_key`，说明 `backend/.env` 中的 API Key 还没有配置成功。

## 启动前端

新开一个终端，在项目根目录运行：

```powershell
cd frontend
npm.cmd run dev
```

浏览器打开：

```text
http://127.0.0.1:3000
```

前端默认请求 `http://127.0.0.1:8010`。如需修改后端地址，可以在启动前端前设置：

```powershell
$env:NEXT_PUBLIC_API_BASE_URL="http://127.0.0.1:8010"
npm.cmd run dev
```

## 测试

后端测试：

```powershell
python -m pytest backend\tests -q
```

前端构建：

```powershell
cd frontend
npm.cmd run build
```

前后端联调建议跑两轮：

1. 标准链路：创建会话，发送 `@小团 周末晚上 4 个人吃饭，预算人均 150，想吃完附近散步`。
2. 异常链路：创建会话，发送 `@小团 today sold_out plan`，确认 mock 恢复分支能返回。
