from __future__ import annotations

import io
import json
import zipfile
import logging
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse

from burnflow.config import AppPaths
from burnflow.generator import BurnOrderGenerator
from burnflow.precheck import precheck_workbook_bytes

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('burnflow.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)


app = FastAPI(title='BurnFlow API', version='1.0.0')
app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)

paths = AppPaths.from_project_root(Path(__file__).resolve().parent)
paths.ensure_directories()
generator = BurnOrderGenerator(paths)


def _save_uploaded_file(uploaded_file: UploadFile, file_bytes: bytes, customer: str) -> Path:
    """
    安全地保存上传的文件
    
    Args:
        uploaded_file: 上传的文件对象
        file_bytes: 文件内容
        customer: 客户名称
        
    Returns:
        保存后的文件路径
        
    Raises:
        ValueError: 如果文件类型或大小不符合要求
    """
    # 检查文件大小（限制为10MB）
    max_size = 10 * 1024 * 1024  # 10MB
    if len(file_bytes) > max_size:
        raise ValueError(f"文件大小超过限制，最大允许10MB")
    
    # 检查文件类型
    filename = uploaded_file.filename or 'source'
    ext = Path(filename).suffix.lower()
    
    if customer == '芯朋':
        if ext != '.xlsx':
            raise ValueError("芯朋客户仅支持 .xlsx 文件")
    else:
        if ext != '.docx':
            raise ValueError("扬贺扬客户仅支持 .docx 文件")
    
    # 生成安全的文件名
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    safe_name = Path(filename).name
    # 移除可能的路径遍历字符
    safe_name = safe_name.replace('..', '').replace('/', '').replace('\\', '')
    target_path = paths.input_dir / f'{timestamp}_{safe_name}'
    
    # 确保目录存在
    target_path.parent.mkdir(parents=True, exist_ok=True)
    
    # 写入文件
    target_path.write_bytes(file_bytes)
    return target_path


def _list_history_files() -> list[Path]:
    files = [path for path in paths.output_dir.glob('USJP*.xlsx') if path.is_file()]
    return sorted(files, key=lambda item: item.stat().st_mtime, reverse=True)


def _serialize_output(path: Path) -> dict[str, object]:
    return {
        'name': path.name,
        'path': str(path),
        'size': path.stat().st_size,
        'modified_time': datetime.fromtimestamp(path.stat().st_mtime).strftime('%Y-%m-%d %H:%M:%S'),
    }


def _write_generation_cache(source_file_name: str, source_path: Path, outputs: list[Path]) -> dict[str, object]:
    payload = {
        'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'source_file_name': source_file_name,
        'source_path': str(source_path),
        'output_count': len(outputs),
        'outputs': [_serialize_output(path) for path in outputs],
    }
    paths.last_generation_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    return payload


def _append_generation_log(source_file_name: str, source_path: Path, outputs: list[Path]) -> dict[str, object]:
    payload = {
        'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'source_file_name': source_file_name,
        'source_path': str(source_path),
        'output_count': len(outputs),
        'output_names': [path.name for path in outputs],
    }
    with paths.generation_log_file.open('a', encoding='utf-8') as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + '\n')
    return payload


def _read_last_generation() -> dict[str, object]:
    try:
        text = paths.last_generation_file.read_text(encoding='utf-8').strip()
        return json.loads(text) if text else {}
    except Exception:
        return {}


def _read_generation_logs(limit: int = 50) -> list[dict[str, object]]:
    if not paths.generation_log_file.exists():
        return []

    items: list[dict[str, object]] = []
    for line in paths.generation_log_file.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            items.append(json.loads(line))
        except json.JSONDecodeError:
            continue

    return list(reversed(items[-limit:]))


@app.get('/api/health')
def health() -> dict[str, str]:
    return {'status': 'ok'}


@app.get('/api/system-status')
def system_status() -> dict[str, object]:
    history_files = _list_history_files()
    return {
        'template_ready': paths.template_file.exists(),
        'template_path': str(paths.template_file),
        'counter_ready': paths.counter_file.exists(),
        'counter_path': str(paths.counter_file),
        'output_dir': str(paths.output_dir),
        'history_count': len(history_files),
        'current_date': datetime.now().strftime('%Y-%m-%d'),
        'last_generation': _read_last_generation(),
    }


@app.get('/api/last-generation')
def last_generation() -> JSONResponse:
    return JSONResponse(_read_last_generation())


@app.get('/api/generation-logs')
def generation_logs(limit: int = Query(50, ge=1, le=200)) -> JSONResponse:
    return JSONResponse({'items': _read_generation_logs(limit)})


@app.post('/api/precheck')
async def precheck(source_file: UploadFile = File(...), customer: str = Form('芯朋')) -> JSONResponse:
    file_bytes = await source_file.read()
    result = precheck_workbook_bytes(file_bytes, source_file.filename or 'source.xlsx', customer)
    return JSONResponse(result.to_dict())


@app.post('/api/generate')
async def generate(source_file: UploadFile = File(...), customer: str = Form('芯朋')) -> JSONResponse:
    """
    生成烧录工单
    
    Args:
        source_file: 上传的源文件
        customer: 客户名称
        
    Returns:
        生成结果
    """
    try:
        logger.info(f"开始生成工单，客户: {customer}, 文件名: {source_file.filename}")
        
        file_bytes = await source_file.read()
        source_name = source_file.filename or 'source.xlsx'
        
        logger.info(f"文件读取完成，大小: {len(file_bytes)} bytes")
        
        # 预检查
        result = precheck_workbook_bytes(file_bytes, source_name, customer)
        if not result.ok:
            logger.warning(f"预检查失败: {result.issues}")
            return JSONResponse({'precheck': result.to_dict(), 'outputs': []}, status_code=400)
        
        # 保存文件
        saved_source_path = _save_uploaded_file(source_file, file_bytes, customer)
        logger.info(f"文件保存成功: {saved_source_path}")
        
        # 生成订单
        output_paths = generator.generate(saved_source_path, customer)
        logger.info(f"订单生成成功，生成了 {len(output_paths)} 个文件")
        
        # 写入缓存和日志
        cache_payload = _write_generation_cache(source_name, saved_source_path, output_paths)
        _append_generation_log(source_name, saved_source_path, output_paths)
        
        logger.info(f"生成完成，工单数量: {len(output_paths)}")
        
        return JSONResponse(
            {
                'precheck': result.to_dict(),
                'source_path': str(saved_source_path),
                'outputs': [_serialize_output(path) for path in output_paths],
                'last_generation': cache_payload,
            }
        )
    except Exception as e:
        logger.error(f"生成过程中出错: {str(e)}", exc_info=True)
        return JSONResponse({'error': str(e)}, status_code=500)


@app.get('/api/history')
def history(
    work_order_query: str = Query('', description='工单号关键词'),
    date_query: str = Query('', description='日期关键词'),
) -> JSONResponse:
    files = _list_history_files()

    if work_order_query.strip():
        keyword = work_order_query.strip().lower()
        files = [path for path in files if keyword in path.name.lower()]

    if date_query.strip():
        date_keyword = date_query.strip().replace('/', '').replace('-', '')
        files = [
            path
            for path in files
            if date_keyword in datetime.fromtimestamp(path.stat().st_mtime).strftime('%Y%m%d')
            or date_keyword in path.name
        ]

    return JSONResponse({'items': [_serialize_output(path) for path in files[:100]]})


@app.get('/api/download/{file_name}')
def download_file(file_name: str) -> FileResponse:
    target_path = paths.output_dir / file_name
    if not target_path.exists():
        raise HTTPException(status_code=404, detail='文件不存在。')
    return FileResponse(target_path, filename=target_path.name)


@app.get('/api/download-zip')
def download_zip(file_names: str = Query(..., description='逗号分隔文件名')) -> StreamingResponse:
    selected_names = [name.strip() for name in file_names.split(',') if name.strip()]
    if not selected_names:
        raise HTTPException(status_code=400, detail='未提供文件名。')

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, mode='w', compression=zipfile.ZIP_DEFLATED) as archive:
        for file_name in selected_names:
            target_path = paths.output_dir / file_name
            if target_path.exists():
                archive.write(target_path, arcname=target_path.name)
    buffer.seek(0)

    return StreamingResponse(
        buffer,
        media_type='application/zip',
        headers={'Content-Disposition': f'attachment; filename="burn_orders_{datetime.now():%Y%m%d_%H%M%S}.zip"'},
    )
