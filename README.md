# BurnFlow

基于 Python API + React 的烧录工单自动化系统。

## 当前入口

- 后端 API：`uvicorn server:app --reload --host 0.0.0.0 --port 8000`
- React 前端：在 `frontend` 目录执行 `npm install`、`npm run dev`
- 浏览器访问：`http://127.0.0.1:5173`

## 目录结构

```text
BurnFlow/
├── 01_Input/
├── 03_Data_Core/
│   ├── Daily_Counter.txt
│   ├── Last_Generation.json
│   └── Generation_Log.jsonl
├── 04_Templates/
├── 05_Output_Generated/
├── burnflow/
├── frontend/
├── server.py
├── main.py
├── app.py
└── requirements.txt
```

## 主要能力

- 上传委托加工单并先做生成前校验
- 按每一行明细生成独立工单
- 保留模板样式、图片和控件资源
- 支持历史查询、按工单号和日期筛选
- 支持最近一次生成缓存
- 支持工单生成日志表
- 支持单文件下载和 ZIP 批量下载

## 说明

- `app.py` 已退役，仅保留提示用途，不再作为正式前端入口。
- `main.py` 仍可用于命令行单次生成。
