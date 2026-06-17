// ==================== 全局状态 ====================
let isProcessing = false;
let abortController = null;

function getApiBaseUrl() {
    return '';
}

function isDebugMode() {
    const debugCheckbox = document.getElementById('debugMode');
    return debugCheckbox && debugCheckbox.checked;
}

function debugLog(...args) {
    if (isDebugMode()) {
        console.log('[DEBUG]', ...args);
    }
}

// ==================== 系统状态检查 ====================
async function checkStatus() {
    try {
        const response = await fetch('/api/status');
        const status = await response.json();
        updateStatusUI(status);
    } catch (error) {
        console.error('检查状态失败:', error);
        document.getElementById('genModelStatus').textContent = '未连接';
        document.getElementById('genModelStatus').className = 'status-value error';
        document.getElementById('ollamaEmbedStatus').textContent = '未连接';
        document.getElementById('ollamaEmbedStatus').className = 'status-value error';
    }
}

function updateStatusUI(status) {
    // DeepSeek API
    const genEl = document.getElementById('genModelStatus');
    if (status.deepseek_api) {
        genEl.textContent = '✅ 已配置';
        genEl.className = 'status-value ok';
    } else {
        genEl.textContent = '⚠️ 未设置 API Key';
        genEl.className = 'status-value warning';
    }

    // Chroma
    const chromaEl = document.getElementById('chromaStatus');
    chromaEl.textContent = status.chroma ? '✅ 正常' : '❌ 异常';
    chromaEl.className = `status-value ${status.chroma ? 'ok' : 'error'}`;

    // 文档数量
    const docCountEl = document.getElementById('docCount');
    if (status.collection_exists) {
        docCountEl.textContent = status.collection_count;
        docCountEl.className = 'status-value ok';
    } else {
        docCountEl.textContent = '未构建';
        docCountEl.className = 'status-value warning';
    }

    // Ollama (嵌入服务)
    const embedEl = document.getElementById('ollamaEmbedStatus');
    embedEl.textContent = status.ollama ? '✅ 运行中' : '❌ 未连接';
    embedEl.className = `status-value ${status.ollama ? 'ok' : 'error'}`;
}

// ==================== 问答功能 ====================
async function askQuestion() {
    const input = document.getElementById('questionInput');
    const question = input.value.trim();

    if (!question || isProcessing) return;

    const streamMode = document.getElementById('streamMode').checked;

    // 添加用户消息
    addMessage(question, 'user');
    input.value = '';

    // 禁用输入
    setProcessing(true);

    if (streamMode) {
        await askQuestionStream(question);
    } else {
        await askQuestionNormal(question);
    }

    setProcessing(false);
}

async function askQuestionNormal(question) {
    const baseUrl = getApiBaseUrl();
    const topK = parseInt(document.getElementById('topK').value) || 8;

    try {
        const response = await fetch(`${baseUrl}/api/ask`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                question: question,
                top_k: topK
            })
        });

        const data = await response.json();

        if (data.error) {
            addMessage(`错误: ${data.error}`, 'error');
        } else {
            addMessage(data.answer, 'assistant');
            displaySources(data.sources);
        }
    } catch (error) {
        addMessage(`请求失败: ${error.message}`, 'error');
    }
}

async function askQuestionStream(question) {
    const baseUrl = getApiBaseUrl();
    const topK = parseInt(document.getElementById('topK').value) || 8;

    // 创建占位消息
    const messageId = 'msg-' + Date.now();
    addMessage('思考中...', 'assistant', messageId);
    const messageEl = document.getElementById(messageId);

    let fullAnswer = '';
    let hasReceivedContent = false;

    try {
        abortController = new AbortController();

        const response = await fetch(`${baseUrl}/api/ask/stream`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                question: question,
                top_k: topK
            }),
            signal: abortController.signal
        });

        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder('utf-8');
        let buffer = '';

        while (true) {
            const { done, value } = await reader.read();

            if (done) {
                debugLog('流读取完成');
                break;
            }

            buffer += decoder.decode(value, { stream: true });

            const lines = buffer.split('\n');
            buffer = lines.pop() || '';

            for (const line of lines) {
                const trimmedLine = line.trim();
                if (!trimmedLine) continue;

                try {
                    const data = JSON.parse(trimmedLine);

                    if (data.type === 'sources') {
                        debugLog('收到来源数据:', data.sources.length, '条');
                        displaySources(data.sources);
                    } else if (data.type === 'content') {
                        if (!hasReceivedContent) {
                            fullAnswer = '';
                            hasReceivedContent = true;
                        }
                        fullAnswer += data.content;
                        messageEl.textContent = fullAnswer;
                        scrollToBottom();
                    } else if (data.type === 'error') {
                        messageEl.textContent = `错误: ${data.message}`;
                        messageEl.className = 'message message-error';
                        console.error('服务器错误:', data.message);
                    } else if (data.type === 'done') {
                        debugLog('生成完成');
                    }
                } catch (e) {
                    console.error('解析流数据失败:', e, '原始数据:', trimmedLine);
                }
            }
        }

        if (buffer.trim()) {
            try {
                const data = JSON.parse(buffer.trim());
                if (data.type === 'content') {
                    fullAnswer += data.content;
                    messageEl.textContent = fullAnswer;
                }
            } catch (e) {
                console.error('处理剩余数据失败:', e);
            }
        }

        if (!hasReceivedContent && fullAnswer === '') {
            messageEl.textContent = '未收到回复，请检查后端服务';
        }

    } catch (error) {
        if (error.name === 'AbortError') {
            messageEl.textContent = '已取消';
        } else {
            messageEl.textContent = `请求失败: ${error.message}`;
            messageEl.className = 'message message-error';
            console.error('请求错误:', error);
        }
    }
}

function handleKeyPress(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
        event.preventDefault();
        askQuestion();
    }
}

function addMessage(content, type, id = null) {
    const history = document.getElementById('chatHistory');

    // 移除欢迎消息
    const welcome = history.querySelector('.welcome-message');
    if (welcome) {
        welcome.remove();
    }

    const messageDiv = document.createElement('div');
    messageDiv.className = `message message-${type}`;
    if (id) messageDiv.id = id;
    messageDiv.textContent = content;

    history.appendChild(messageDiv);
    scrollToBottom();
}

function displaySources(sources) {
    const panel = document.getElementById('sourcesPanel');
    const list = document.getElementById('sourcesList');

    if (!sources || sources.length === 0) {
        panel.style.display = 'none';
        return;
    }

    list.innerHTML = '';

    sources.forEach(source => {
        const item = document.createElement('div');
        item.className = 'source-item';

        item.innerHTML = `
            <div class="source-rank">[${source.rank}] 距离: ${source.distance}</div>
            <div class="source-title">${escapeHtml(source.title)}</div>
            <div class="source-meta">
                ${source.year ? `年份: ${source.year}<br>` : ''}
                ${source.journal ? `期刊: ${escapeHtml(source.journal)}<br>` : ''}
                ${source.doi ? `DOI: ${escapeHtml(source.doi)}<br>` : ''}
                ${source.section_title ? `章节: ${escapeHtml(source.section_title)}<br>` : ''}
                ${source.keywords ? `关键词: ${escapeHtml(source.keywords)}` : ''}
            </div>
        `;

        list.appendChild(item);
    });

    panel.style.display = 'block';
}

function clearChat() {
    const history = document.getElementById('chatHistory');
    history.innerHTML = `
        <div class="welcome-message">
            <h3>欢迎使用 Siloxane RAG 系统</h3>
            <p>请输入关于硅氧烷、氟硅化合物、环境污染物的问题</p>
            <div class="example-questions">
                <p><strong>示例问题：</strong></p>
                <ul>
                    <li>硅氧烷低聚物在质谱中如何识别？</li>
                    <li>环状硅氧烷的结构特征是什么？</li>
                    <li>GC-MS 和 LC-MS 在硅氧烷分析中的应用</li>
                </ul>
            </div>
        </div>
    `;

    document.getElementById('sourcesPanel').style.display = 'none';
}

function setProcessing(processing) {
    isProcessing = processing;
    const btn = document.getElementById('askBtn');
    const input = document.getElementById('questionInput');

    if (processing) {
        btn.disabled = true;
        btn.textContent = '处理中...';
        input.disabled = true;
    } else {
        btn.disabled = false;
        btn.textContent = '发送';
        input.disabled = false;
        input.focus();
    }
}

function scrollToBottom() {
    const history = document.getElementById('chatHistory');
    history.scrollTop = history.scrollHeight;
}

// ==================== 构建向量库 ====================
function showBuildModal() {
    document.getElementById('buildModal').classList.add('active');
}

function closeBuildModal() {
    document.getElementById('buildModal').classList.remove('active');
    document.getElementById('buildProgress').style.display = 'none';
    document.getElementById('buildLog').innerHTML = '';
}

async function startBuild() {
    const baseUrl = getApiBaseUrl();
    const rebuild = document.getElementById('rebuildCheck').checked;
    const buildBtn = document.getElementById('buildBtn');
    const progressContainer = document.getElementById('buildProgress');
    const progressFill = document.getElementById('progressFill');
    const progressText = document.getElementById('progressText');
    const buildLog = document.getElementById('buildLog');

    buildBtn.disabled = true;
    progressContainer.style.display = 'block';
    buildLog.innerHTML = '';

    addLog('开始构建向量库...', 'info');

    try {
        const response = await fetch(`${baseUrl}/api/build`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ rebuild: rebuild })
        });

        const data = await response.json();

        if (data.error) {
            addLog(`错误: ${data.error}`, 'error');
        } else {
            addLog('构建完成！', 'success');
            addLog(`总文档数: ${data.result.total}`, 'info');
            addLog(`跳过空文本: ${data.result.skipped_empty}`, 'info');
            addLog(`跳过过短: ${data.result.skipped_short}`, 'info');
            addLog(`Collection 文档数: ${data.result.collection_count}`, 'success');

            progressFill.style.width = '100%';
            progressText.textContent = '完成！';

            // 刷新状态
            setTimeout(() => {
                checkStatus();
                loadStats();
            }, 1000);
        }
    } catch (error) {
        addLog(`请求失败: ${error.message}`, 'error');
    } finally {
        buildBtn.disabled = false;
    }
}

function addLog(message, type = 'info') {
    const buildLog = document.getElementById('buildLog');
    const entry = document.createElement('div');
    entry.className = `log-entry ${type}`;
    entry.textContent = `[${new Date().toLocaleTimeString()}] ${message}`;
    buildLog.appendChild(entry);
    buildLog.scrollTop = buildLog.scrollHeight;
}

// ==================== 统计信息 ====================
async function loadStats() {
    const baseUrl = getApiBaseUrl();

    try {
        const response = await fetch(`${baseUrl}/api/stats`);
        const stats = await response.json();

        const panel = document.getElementById('statsPanel');
        const content = document.getElementById('statsContent');

        if (!stats.exists) {
            content.innerHTML = '<p style="color: #999;">向量库尚未构建</p>';
            panel.style.display = 'block';
            return;
        }

        content.innerHTML = `
            <div class="stat-item">
                <div class="stat-label">文档总数</div>
                <div class="stat-value">${stats.count}</div>
            </div>
            ${stats.unique_titles_sample ? `
            <div class="stat-item">
                <div class="stat-label">独特标题 (采样)</div>
                <div class="stat-value">${stats.unique_titles_sample}</div>
            </div>
            ` : ''}
            ${stats.unique_journals_sample ? `
            <div class="stat-item">
                <div class="stat-label">独特期刊 (采样)</div>
                <div class="stat-value">${stats.unique_journals_sample}</div>
            </div>
            ` : ''}
            ${stats.year_range_sample ? `
            <div class="stat-item">
                <div class="stat-label">年份范围 (采样)</div>
                <div class="stat-value">${stats.year_range_sample}</div>
            </div>
            ` : ''}
        `;

        panel.style.display = 'block';
    } catch (error) {
        console.error('加载统计失败:', error);
    }
}

// ==================== 测试检索 ====================
function testRetrieval() {
    document.getElementById('testModal').classList.add('active');
}

function closeTestModal() {
    document.getElementById('testModal').classList.remove('active');
    document.getElementById('testResults').innerHTML = '';
}

async function runTestQuery(question) {
    const baseUrl = getApiBaseUrl();
    const resultsDiv = document.getElementById('testResults');
    resultsDiv.innerHTML = '<p class="loading-dots">检索中</p>';

    try {
        const response = await fetch(`${baseUrl}/api/retrieve`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                question: question,
                top_k: 5
            })
        });

        const data = await response.json();

        if (data.error) {
            resultsDiv.innerHTML = `<p style="color: red;">错误: ${data.error}</p>`;
            return;
        }

        let html = `
            <div style="margin-bottom: 15px;">
                <strong>问题:</strong> ${escapeHtml(question)}
            </div>
            <div style="margin-bottom: 10px;">
                <strong>找到 ${data.sources.length} 个相关文档</strong>
            </div>
        `;

        data.sources.forEach(source => {
            html += `
                <div class="source-item">
                    <div class="source-rank">[${source.rank}] 距离: ${source.distance}</div>
                    <div class="source-title">${escapeHtml(source.title)}</div>
                    <div class="source-meta">
                        ${source.year ? `年份: ${source.year}<br>` : ''}
                        ${source.journal ? `期刊: ${escapeHtml(source.journal)}<br>` : ''}
                        ${source.methods ? `方法: ${escapeHtml(source.methods)}` : ''}
                    </div>
                </div>
            `;
        });

        resultsDiv.innerHTML = html;

    } catch (error) {
        resultsDiv.innerHTML = `<p style="color: red;">请求失败: ${error.message}</p>`;
    }
}

// ==================== 工具函数 ====================
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// 页面加载后自动检查状态
document.addEventListener('DOMContentLoaded', () => {
    checkStatus();
    loadStats();
});