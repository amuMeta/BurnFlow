import { useEffect, useMemo, useState } from 'react'
import {
  buildDownloadUrl,
  buildZipUrl,
  fetchGenerationLogs,
  fetchHistory,
  fetchLastGeneration,
  fetchSystemStatus,
  generateOrders,
  precheckFile,
} from './api'

const emptyCheck = {
  ok: true,
  source_name: '',
  customer_order_no: '',
  detail_count: 0,
  issues: [],
  warnings: [],
}

function MetricCard({ label, value, tone = 'default' }) {
  return (
    <div className={`metric-card metric-card--${tone}`}>
      <div className="metric-label">{label}</div>
      <div className="metric-value">{value}</div>
    </div>
  )
}

function StatusBadge({ ok, text }) {
  return <span className={`status-badge ${ok ? 'ok' : 'warn'}`}>{text}</span>
}

export default function App() {
  const [systemStatus, setSystemStatus] = useState(null)
  const [selectedFile, setSelectedFile] = useState(null)
  const [selectedCustomer, setSelectedCustomer] = useState('芯朋')
  const [precheck, setPrecheck] = useState(emptyCheck)
  const [generated, setGenerated] = useState([])
  const [sourcePath, setSourcePath] = useState('')
  const [historyItems, setHistoryItems] = useState([])
  const [generationLogs, setGenerationLogs] = useState([])
  const [lastGeneration, setLastGeneration] = useState(null)
  const [historyFilter, setHistoryFilter] = useState({ workOrderQuery: '', dateQuery: '' })
  const [isChecking, setIsChecking] = useState(false)
  const [isGenerating, setIsGenerating] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')
  
  // 下拉框状态管理
  const [isHistoryDropdownOpen, setIsHistoryDropdownOpen] = useState(false)
  const [isLastGenDropdownOpen, setIsLastGenDropdownOpen] = useState(false)
  const [selectedHistoryFile, setSelectedHistoryFile] = useState(null)
  const [selectedLastGenFile, setSelectedLastGenFile] = useState(null)
  
  // 分页状态管理
  const [currentPage, setCurrentPage] = useState(1)
  const [itemsPerPage, setItemsPerPage] = useState(10)

  useEffect(() => {
    loadSystemStatus()
    loadHistory()
    loadLastGeneration()
    loadGenerationLogs()
  }, [])

  async function loadSystemStatus() {
    try {
      const data = await fetchSystemStatus()
      setSystemStatus(data)
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  async function loadHistory(filter = historyFilter) {
    try {
      const data = await fetchHistory(filter)
      setHistoryItems(data.items || [])
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  async function loadLastGeneration() {
    try {
      const data = await fetchLastGeneration()
      setLastGeneration(data && Object.keys(data).length ? data : null)
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  async function loadGenerationLogs() {
    try {
      const data = await fetchGenerationLogs(30)
      setGenerationLogs(data.items || [])
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  async function handlePrecheck() {
    if (!selectedFile) {
      setErrorMessage('请先选择委托加工单。')
      return
    }

    try {
      setIsChecking(true)
      setErrorMessage('')
      const result = await precheckFile(selectedFile, selectedCustomer)
      setPrecheck(result)
    } catch (error) {
      setErrorMessage(error.message)
    } finally {
      setIsChecking(false)
    }
  }

  async function handleGenerate() {
    if (!selectedFile) {
      setErrorMessage('请先选择委托加工单。')
      return
    }

    try {
      setIsGenerating(true)
      setErrorMessage('')
      const result = await generateOrders(selectedFile, selectedCustomer)
      setPrecheck(result.precheck || emptyCheck)
      setGenerated(result.outputs || [])
      setSourcePath(result.source_path || '')
      setLastGeneration(result.last_generation || null)
      await loadSystemStatus()
      await loadHistory()
      await loadGenerationLogs()
    } catch (error) {
      setErrorMessage(error.message)
    } finally {
      setIsGenerating(false)
    }
  }

  function handleReset() {
    setSelectedFile(null)
    setSelectedCustomer('芯朋')
    setPrecheck(emptyCheck)
    setGenerated([])
    setSourcePath('')
    setErrorMessage('')
    const input = document.getElementById('source-file-input')
    if (input) input.value = ''
  }

  const zipUrl = useMemo(() => {
    if (!generated.length) return ''
    return buildZipUrl(generated.map((item) => item.name))
  }, [generated])

  const lastGenerationZipUrl = useMemo(() => {
    if (!lastGeneration?.outputs?.length) return ''
    return buildZipUrl(lastGeneration.outputs.map((item) => item.name))
  }, [lastGeneration])
  
  // 过滤后的历史项目
  const filteredHistoryItems = useMemo(() => {
    if (selectedHistoryFile) {
      // 如果选择了文件，只显示该文件
      return historyItems.filter(item => 
        item.name === selectedHistoryFile.name && 
        item.modified_time === selectedHistoryFile.modified_time
      )
    }
    // 否则显示所有文件
    return historyItems
  }, [historyItems, selectedHistoryFile])
  
  // 分页计算
  const paginatedHistoryItems = useMemo(() => {
    const startIndex = (currentPage - 1) * itemsPerPage
    const endIndex = startIndex + itemsPerPage
    return filteredHistoryItems.slice(startIndex, endIndex)
  }, [filteredHistoryItems, currentPage, itemsPerPage])
  
  const totalPages = useMemo(() => {
    return Math.ceil(filteredHistoryItems.length / itemsPerPage)
  }, [filteredHistoryItems, itemsPerPage])

  return (
    <div className="page-shell">
      <section className="hero-panel">
        <div>
          <p className="eyebrow">BurnFlow React Workstation</p>
          <h1>烧录工单自动生成工作台</h1>
          <p className="hero-copy">
            统一 React 入口已接管现场工作台。支持上传校验、批量生成、最近一次生成缓存、历史筛选和工单生成日志表，适合产线连续作业。
          </p>
        </div>
        <div className="hero-badges">
          <StatusBadge ok={Boolean(systemStatus?.template_ready)} text={systemStatus?.template_ready ? '模板已就绪' : '模板缺失'} />
          <StatusBadge ok={Boolean(systemStatus?.counter_ready)} text={systemStatus?.counter_ready ? '计数器正常' : '计数器未初始化'} />
        </div>
      </section>

      <section className="metrics-grid">
        <MetricCard label="当前日期" value={systemStatus?.current_date || '--'} tone="cyan" />
        <MetricCard label="历史工单数" value={systemStatus?.history_count ?? '--'} tone="blue" />
        <MetricCard label="模板状态" value={systemStatus?.template_ready ? '就绪' : '缺失'} tone={systemStatus?.template_ready ? 'green' : 'orange'} />
        <MetricCard label="最近一次生成数" value={lastGeneration?.output_count ?? 0} tone="slate" />
      </section>

      {errorMessage ? <div className="alert error">{errorMessage}</div> : null}

      <section className="content-grid">
        <div className="panel panel--main">
          <div className="panel-header">
            <div>
              <p className="panel-tag">生产操作</p>
              <h2>上传与生成</h2>
            </div>
          </div>

          <label className="upload-box" htmlFor="source-file-input">
            <input
              id="source-file-input"
              type="file"
              accept={selectedCustomer === '芯朋' ? '.xlsx' : '.docx'}
              onChange={(event) => setSelectedFile(event.target.files?.[0] || null)}
            />
            <div className="upload-title">拖拽或选择委托加工单</div>
            <div className="upload-hint">{selectedCustomer === '芯朋' ? '仅支持 .xlsx 文件' : '仅支持 .docx 文件'}，生成前会自动做字段校验。</div>
            <div className="upload-file">{selectedFile ? selectedFile.name : '尚未选择文件'}</div>
          </label>

          <div className="customer-selector">
            <label htmlFor="customer-select">选择客户：</label>
            <select
              id="customer-select"
              value={selectedCustomer}
              onChange={(event) => setSelectedCustomer(event.target.value)}
              disabled={isChecking || isGenerating}
            >
              <option value="芯朋">芯朋</option>
              <option value="扬贺扬">扬贺扬</option>
            </select>
          </div>

          <div className="button-row">
            <button className="btn secondary" onClick={handlePrecheck} disabled={isChecking || isGenerating}>
              {isChecking ? '校验中...' : '先做校验'}
            </button>
            <button className="btn primary" onClick={handleGenerate} disabled={isChecking || isGenerating}>
              {isGenerating ? '生成中...' : '开始生成工单'}
            </button>
            <button className="btn ghost" onClick={handleReset} disabled={isChecking || isGenerating}>
              重新开始
            </button>
          </div>

          <div className="check-panel">
            <div className="check-header">
              <h3>生成前校验</h3>
              <span className={`pill ${precheck.ok ? 'ok' : 'warn'}`}>{precheck.ok ? '可生成' : '需修正'}</span>
            </div>
            <div className="check-meta">
              <span>客户订单号：{precheck.customer_order_no || '--'}</span>
              <span>识别明细行：{precheck.detail_count}</span>
            </div>
            {precheck.issues.length ? (
              <ul className="issue-list issue-list--error">
                {precheck.issues.map((issue) => (
                  <li key={issue}>{issue}</li>
                ))}
              </ul>
            ) : (
              <div className="placeholder">未发现阻塞生成的问题。</div>
            )}
            {precheck.warnings.length ? (
              <ul className="issue-list issue-list--warn">
                {precheck.warnings.map((warning) => (
                  <li key={warning}>{warning}</li>
                ))}
              </ul>
            ) : null}
          </div>
        </div>

        <div className="panel panel--side">
          <div className="panel-header">
            <div>
              <p className="panel-tag">系统信息</p>
              <h2>运行状态</h2>
            </div>
          </div>
          <div className="info-list">
            <div><strong>模板路径</strong><span>{systemStatus?.template_path || '--'}</span></div>
            <div><strong>计数器文件</strong><span>{systemStatus?.counter_path || '--'}</span></div>
            <div><strong>输出目录</strong><span>{systemStatus?.output_dir || '--'}</span></div>
          </div>
          <div className="tips-card">
            <h3>现场建议</h3>
            <p>先校验再生成，能在产线使用前及时发现缺字段问题。</p>
            <p>刷新页面后，“最近一次生成缓存”和“生成日志表”仍会保留。</p>
          </div>
        </div>
      </section>

      <section className="content-grid bottom-grid">
        <div className="panel panel--main">
          <div className="panel-header">
            <div>
              <p className="panel-tag">结果区</p>
              <h2>本次生成</h2>
            </div>
          </div>
          <div className="source-line">来源文件：{sourcePath || '--'}</div>
          <div className="result-actions">
            <a className={`btn primary ${!generated.length ? 'disabled' : ''}`} href={zipUrl || '#'}>
              批量下载 ZIP
            </a>
          </div>
          <div className="result-list">
            {generated.length ? generated.map((item) => (
              <div className="result-row" key={item.name}>
                <div>
                  <div className="result-name">{item.name}</div>
                  <div className="result-meta">{item.modified_time} · {(item.size / 1024).toFixed(1)} KB</div>
                </div>
                <a className="btn secondary small" href={buildDownloadUrl(item.name)}>下载</a>
              </div>
            )) : <div className="placeholder">尚未生成工单。</div>}
          </div>
        </div>

        <div className="panel panel--side">
          <div className="panel-header">
            <div>
              <p className="panel-tag">最近一次生成缓存</p>
              <h2>快速回看</h2>
            </div>
          </div>
          {lastGeneration ? (
            <>
              <div className="cache-summary">
                <div><strong>生成时间</strong><span>{lastGeneration.generated_at}</span></div>
                <div><strong>来源文件</strong><span>{lastGeneration.source_file_name}</span></div>
                <div><strong>工单数量</strong><span>{lastGeneration.output_count}</span></div>
              </div>
              <div className="result-actions compact">
                <a className={`btn secondary ${!lastGeneration?.outputs?.length ? 'disabled' : ''}`} href={lastGenerationZipUrl || '#'}>
                  下载最近一次 ZIP
                </a>
              </div>
              
              {/* 文件选择下拉框 */}
              <div className="file-dropdown">
                <div 
                  className="dropdown-toggle" 
                  onClick={() => setIsLastGenDropdownOpen(!isLastGenDropdownOpen)}
                >
                  <span>选择文件：</span>
                  <span className="dropdown-value">
                    {selectedLastGenFile ? selectedLastGenFile.name : '请选择文件'}
                  </span>
                  <span className={`dropdown-arrow ${isLastGenDropdownOpen ? 'open' : ''}`}>▼</span>
                </div>
                {isLastGenDropdownOpen && (
                  <div className="dropdown-menu">
                    {selectedLastGenFile && (
                      <div 
                        className="dropdown-item dropdown-item--clear"
                        onClick={() => {
                          setSelectedLastGenFile(null)
                          setIsLastGenDropdownOpen(false)
                        }}
                      >
                        <div className="dropdown-item-name">清除选择</div>
                        <div className="dropdown-item-meta">恢复显示所有文件</div>
                      </div>
                    )}
                    {selectedLastGenFile && (
                      <div className="dropdown-divider"></div>
                    )}
                    {lastGeneration.outputs?.map((item) => (
                      <div 
                        key={item.name} 
                        className="dropdown-item"
                        onClick={() => {
                          setSelectedLastGenFile(item)
                          setIsLastGenDropdownOpen(false)
                        }}
                      >
                        <div className="dropdown-item-name">{item.name}</div>
                        <div className="dropdown-item-meta">{item.modified_time}</div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
              
              <div className="history-list compact-list">
                {(selectedLastGenFile ? [selectedLastGenFile] : lastGeneration.outputs)?.map((item) => (
                  <div className="history-row" key={item.name}>
                    <div>
                      <div className="result-name">{item.name}</div>
                      <div className="result-meta">{item.modified_time}</div>
                    </div>
                    <a className="btn ghost small" href={buildDownloadUrl(item.name)}>下载</a>
                  </div>
                ))}
              </div>
            </>
          ) : <div className="placeholder">暂无最近一次生成缓存。</div>}
        </div>
      </section>

      <section className="content-grid bottom-grid">
        <div className="panel panel--main">
          <div className="panel-header">
            <div>
              <p className="panel-tag">历史查询</p>
              <h2>查找旧工单</h2>
            </div>
          </div>
          <div className="filter-grid">
            <input
              className="text-input"
              placeholder="按工单号筛选，例如 USJP20260401"
              value={historyFilter.workOrderQuery}
              onChange={(event) => setHistoryFilter((prev) => ({ ...prev, workOrderQuery: event.target.value }))}
            />
            <input
              className="text-input"
              placeholder="按日期筛选，例如 2026-04-01"
              value={historyFilter.dateQuery}
              onChange={(event) => setHistoryFilter((prev) => ({ ...prev, dateQuery: event.target.value }))}
            />
            <button className="btn secondary" onClick={() => loadHistory()}>查询</button>
          </div>
          
          {/* 文件选择下拉框 */}
          <div className="file-dropdown">
            <div 
              className="dropdown-toggle" 
              onClick={() => setIsHistoryDropdownOpen(!isHistoryDropdownOpen)}
            >
              <span>选择文件：</span>
              <span className="dropdown-value">
                {selectedHistoryFile ? selectedHistoryFile.name : '请选择文件'}
              </span>
              <span className={`dropdown-arrow ${isHistoryDropdownOpen ? 'open' : ''}`}>▼</span>
            </div>
            {isHistoryDropdownOpen && (
              <div className="dropdown-menu">
                {selectedHistoryFile && (
                  <div 
                    className="dropdown-item dropdown-item--clear"
                    onClick={() => {
                      setSelectedHistoryFile(null)
                      setIsHistoryDropdownOpen(false)
                      setCurrentPage(1) // 重置到第一页
                    }}
                  >
                    <div className="dropdown-item-name">清除选择</div>
                    <div className="dropdown-item-meta">恢复显示所有文件</div>
                  </div>
                )}
                {selectedHistoryFile && (
                  <div className="dropdown-divider"></div>
                )}
                {historyItems.slice(0, 5).map((item) => (
                  <div 
                    key={`${item.name}-${item.modified_time}`} 
                    className="dropdown-item"
                    onClick={() => {
                      setSelectedHistoryFile(item)
                      setIsHistoryDropdownOpen(false)
                      setCurrentPage(1) // 重置到第一页
                    }}
                  >
                    <div className="dropdown-item-name">{item.name}</div>
                    <div className="dropdown-item-meta">{item.modified_time}</div>
                  </div>
                ))}
                {historyItems.length > 5 && (
                  <div className="dropdown-divider"></div>
                )}
                {historyItems.slice(5).map((item) => (
                  <div 
                    key={`${item.name}-${item.modified_time}`} 
                    className="dropdown-item"
                    onClick={() => {
                      setSelectedHistoryFile(item)
                      setIsHistoryDropdownOpen(false)
                      setCurrentPage(1) // 重置到第一页
                    }}
                  >
                    <div className="dropdown-item-name">{item.name}</div>
                    <div className="dropdown-item-meta">{item.modified_time}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
          
          <div className="history-list">
            {paginatedHistoryItems.length ? paginatedHistoryItems.map((item) => (
              <div className="history-row" key={`${item.name}-${item.modified_time}`}>
                <div>
                  <div className="result-name">{item.name}</div>
                  <div className="result-meta">{item.modified_time}</div>
                </div>
                <a className="btn ghost small" href={buildDownloadUrl(item.name)}>下载</a>
              </div>
            )) : <div className="placeholder">暂无匹配记录。</div>}
          </div>
          
          {/* 分页控件 */}
          {totalPages > 1 && (
            <div className="pagination">
              <button 
                className={`btn secondary small ${currentPage === 1 ? 'disabled' : ''}`}
                onClick={() => setCurrentPage(prev => Math.max(prev - 1, 1))}
                disabled={currentPage === 1}
              >
                上一页
              </button>
              <span className="pagination-info">
                第 {currentPage} 页，共 {totalPages} 页
              </span>
              <button 
                className={`btn secondary small ${currentPage === totalPages ? 'disabled' : ''}`}
                onClick={() => setCurrentPage(prev => Math.min(prev + 1, totalPages))}
                disabled={currentPage === totalPages}
              >
                下一页
              </button>
            </div>
          )}
        </div>

        <div className="panel panel--side">
          <div className="panel-header">
            <div>
              <p className="panel-tag">工单生成日志表</p>
              <h2>操作追溯</h2>
            </div>
          </div>
          <div className="log-table">
            <div className="log-table__head">
              <span>生成时间</span>
              <span>来源文件</span>
              <span>数量</span>
            </div>
            {generationLogs.length ? generationLogs.map((item, index) => (
              <div className="log-table__row" key={`${item.generated_at}-${index}`}>
                <span>{item.generated_at}</span>
                <span title={item.source_file_name}>{item.source_file_name}</span>
                <span>{item.output_count}</span>
              </div>
            )) : <div className="placeholder">暂无生成日志。</div>}
          </div>
        </div>
      </section>
    </div>
  )
}
