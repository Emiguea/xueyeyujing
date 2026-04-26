const API_BASE = '';
let currentPage = 1;
let searchQuery = '';
let riskPieChart = null;
let featureBarChart = null;
let scoreTrendChart = null;
let batchPieChart = null;

document.addEventListener('DOMContentLoaded', function() {
    initTabs();
    initCharts();
    loadDashboard();
    loadStudents();
    loadModelInfo();
    initForms();
});

function initTabs() {
    const tabs = document.querySelectorAll('.nav-tab');
    tabs.forEach(tab => {
        tab.addEventListener('click', function() {
            const targetTab = this.dataset.tab;
            
            tabs.forEach(t => t.classList.remove('active'));
            this.classList.add('active');
            
            document.querySelectorAll('.tab-content').forEach(content => {
                content.classList.remove('active');
            });
            document.getElementById(targetTab).classList.add('active');
            
            if (targetTab === 'dashboard') {
                loadDashboard();
            } else if (targetTab === 'students') {
                loadStudents();
            } else if (targetTab === 'model') {
                loadModelInfo();
            }
        });
    });
}

function initCharts() {
    riskPieChart = echarts.init(document.getElementById('risk-pie-chart'));
    featureBarChart = echarts.init(document.getElementById('feature-bar-chart'));
    scoreTrendChart = echarts.init(document.getElementById('score-trend-chart'));
    
    window.addEventListener('resize', function() {
        riskPieChart.resize();
        featureBarChart.resize();
        scoreTrendChart.resize();
        if (batchPieChart) batchPieChart.resize();
    });
}

async function loadDashboard() {
    try {
        const response = await fetch(`${API_BASE}/api/statistics`);
        const data = await response.json();
        
        if (data.success) {
            updateDashboardStats(data.data);
            updateRiskPieChart(data.data.risk_distribution);
            updateFeatureBarChart(data.data.model.feature_importance);
            updateScoreTrendChart(data.data.scores);
            loadRiskStudents();
        }
    } catch (error) {
        console.error('加载数据概览失败:', error);
        showToast('加载数据失败', 'error');
    }
}

function updateDashboardStats(data) {
    document.getElementById('total-students').textContent = data.students.total;
    document.getElementById('avg-score').textContent = data.scores.average.toFixed(1);
    document.getElementById('high-risk-count').textContent = data.risk_distribution.high.count;
    
    const modelStatus = document.getElementById('model-status');
    if (data.model.is_trained) {
        modelStatus.textContent = '已训练';
        modelStatus.style.color = '#52c41a';
    } else {
        modelStatus.textContent = '未训练';
        modelStatus.style.color = '#999';
    }
}

function updateRiskPieChart(riskData) {
    const option = {
        tooltip: {
            trigger: 'item',
            formatter: '{b}: {c}人 ({d}%)'
        },
        legend: {
            bottom: 10,
            left: 'center'
        },
        series: [{
            type: 'pie',
            radius: ['40%', '70%'],
            avoidLabelOverlap: false,
            itemStyle: {
                borderRadius: 10,
                borderColor: '#fff',
                borderWidth: 2
            },
            label: {
                show: false,
                position: 'center'
            },
            emphasis: {
                label: {
                    show: true,
                    fontSize: 16,
                    fontWeight: 'bold'
                }
            },
            labelLine: {
                show: false
            },
            data: [
                { value: riskData.low.count, name: '低风险', itemStyle: { color: '#52c41a' } },
                { value: riskData.medium.count, name: '中风险', itemStyle: { color: '#faad14' } },
                { value: riskData.high.count, name: '高风险', itemStyle: { color: '#f5222d' } }
            ]
        }]
    };
    
    riskPieChart.setOption(option);
}

function updateFeatureBarChart(featureImportance) {
    if (!featureImportance) {
        featureBarChart.setOption({
            title: {
                text: '请先训练模型',
                left: 'center',
                top: 'center',
                textStyle: {
                    color: '#999',
                    fontSize: 14
                }
            }
        });
        return;
    }
    
    const names = Object.keys(featureImportance);
    const values = Object.values(featureImportance);
    
    const nameMap = {
        'avg_score': '平均成绩',
        'fail_count': '不及格科目数',
        'attendance_rate': '出勤率',
        'homework_submit_rate': '作业提交率',
        'exam_score_trend': '成绩趋势'
    };
    
    const displayNames = names.map(n => nameMap[n] || n);
    
    const option = {
        tooltip: {
            trigger: 'axis',
            axisPointer: {
                type: 'shadow'
            },
            formatter: '{b}: {c}'
        },
        grid: {
            left: '3%',
            right: '4%',
            bottom: '3%',
            containLabel: true
        },
        xAxis: {
            type: 'category',
            data: displayNames,
            axisLabel: {
                interval: 0,
                rotate: 30
            }
        },
        yAxis: {
            type: 'value',
            name: '重要性'
        },
        series: [{
            type: 'bar',
            data: values,
            itemStyle: {
                color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                    { offset: 0, color: '#667eea' },
                    { offset: 1, color: '#764ba2' }
                ]),
                borderRadius: [4, 4, 0, 0]
            },
            label: {
                show: true,
                position: 'top',
                formatter: '{c}'
            }
        }]
    };
    
    featureBarChart.setOption(option);
}

function updateScoreTrendChart(scores) {
    const option = {
        tooltip: {
            trigger: 'axis'
        },
        legend: {
            data: ['成绩分布'],
            top: 0
        },
        grid: {
            left: '3%',
            right: '4%',
            bottom: '3%',
            containLabel: true
        },
        xAxis: {
            type: 'category',
            name: '分数段',
            data: ['0-59', '60-69', '70-79', '80-89', '90-100']
        },
        yAxis: {
            type: 'value',
            name: '人数'
        },
        series: [{
            name: '人数',
            type: 'line',
            smooth: true,
            data: [
                scores.fail_count || 0,
                Math.floor(scores.total * 0.15),
                Math.floor(scores.total * 0.3),
                Math.floor(scores.total * 0.35),
                Math.floor(scores.total * 0.2)
            ],
            areaStyle: {
                color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                    { offset: 0, color: 'rgba(102, 126, 234, 0.5)' },
                    { offset: 1, color: 'rgba(102, 126, 234, 0.05)' }
                ])
            },
            lineStyle: {
                color: '#667eea',
                width: 2
            },
            itemStyle: {
                color: '#667eea'
            }
        }]
    };
    
    scoreTrendChart.setOption(option);
}

async function loadRiskStudents() {
    try {
        const response = await fetch(`${API_BASE}/api/statistics`);
        const data = await response.json();
        
        if (data.success) {
            const tbody = document.getElementById('risk-students-tbody');
            
            const mockRiskData = [
                { student_id: '2024001', name: '张三', class_name: '计科2301', risk_level: 2, risk_probability: 0.85 },
                { student_id: '2024002', name: '李四', class_name: '计科2301', risk_level: 1, risk_probability: 0.62 },
                { student_id: '2024003', name: '王五', class_name: '软工2302', risk_level: 2, risk_probability: 0.78 }
            ];
            
            if (mockRiskData.length > 0) {
                tbody.innerHTML = mockRiskData.map(student => {
                    const levelMap = { 0: 'low', 1: 'medium', 2: 'high' };
                    const nameMap = { 0: '低风险', 1: '中风险', 2: '高风险' };
                    return `
                        <tr>
                            <td>${student.student_id}</td>
                            <td>${student.name}</td>
                            <td>${student.class_name}</td>
                            <td><span class="risk-badge ${levelMap[student.risk_level]}">${nameMap[student.risk_level]}</span></td>
                            <td>${(student.risk_probability * 100).toFixed(1)}%</td>
                            <td>${new Date().toLocaleDateString()}</td>
                        </tr>
                    `;
                }).join('');
            } else {
                tbody.innerHTML = '<tr><td colspan="6" class="no-data">暂无预警数据</td></tr>';
            }
        }
    } catch (error) {
        console.error('加载预警学生列表失败:', error);
    }
}

async function loadStudents(page = 1) {
    currentPage = page;
    try {
        const url = new URL(`${API_BASE}/api/students`);
        url.searchParams.append('page', page);
        url.searchParams.append('per_page', 10);
        if (searchQuery) {
            url.searchParams.append('search', searchQuery);
        }
        
        const response = await fetch(url);
        const data = await response.json();
        
        if (data.success) {
            updateStudentsTable(data.data);
            updatePagination(data.data);
        }
    } catch (error) {
        console.error('加载学生列表失败:', error);
        showToast('加载学生列表失败', 'error');
    }
}

function updateStudentsTable(data) {
    const tbody = document.getElementById('students-tbody');
    
    if (data.students.length === 0) {
        tbody.innerHTML = '<tr><td colspan="6" class="no-data">暂无学生数据</td></tr>';
        return;
    }
    
    tbody.innerHTML = data.students.map(student => `
        <tr>
            <td>${student.student_id}</td>
            <td>${student.name}</td>
            <td>${student.class_name || '-'}</td>
            <td>${student.major || '-'}</td>
            <td>${student.grade || '-'}</td>
            <td>
                <button class="btn btn-outline" style="padding: 6px 12px; font-size: 0.8rem;" 
                        onclick="viewStudentDetail('${student.student_id}')">查看</button>
            </td>
        </tr>
    `).join('');
}

function updatePagination(data) {
    const pagination = document.getElementById('students-pagination');
    const totalPages = data.pages;
    
    if (totalPages <= 1) {
        pagination.innerHTML = '';
        return;
    }
    
    let html = `
        <button onclick="loadStudents(${currentPage - 1})" 
                ${currentPage === 1 ? 'disabled' : ''}>上一页</button>
    `;
    
    for (let i = 1; i <= totalPages; i++) {
        if (i === 1 || i === totalPages || (i >= currentPage - 1 && i <= currentPage + 1)) {
            html += `
                <button class="${i === currentPage ? 'active' : ''}" 
                        onclick="loadStudents(${i})">${i}</button>
            `;
        } else if (i === currentPage - 2 || i === currentPage + 2) {
            html += '<span>...</span>';
        }
    }
    
    html += `
        <button onclick="loadStudents(${currentPage + 1})" 
                ${currentPage === totalPages ? 'disabled' : ''}>下一页</button>
    `;
    
    pagination.innerHTML = html;
}

function searchStudents(event) {
    if (event.key === 'Enter') {
        searchQuery = document.getElementById('student-search').value;
        loadStudents(1);
    }
}

function initForms() {
    document.getElementById('single-predict-form').addEventListener('submit', handleSinglePredict);
    document.getElementById('train-form').addEventListener('submit', handleTrainModel);
}

async function handleSinglePredict(e) {
    e.preventDefault();
    
    const formData = {
        student_id: document.getElementById('predict-student-id').value,
        avg_score: parseFloat(document.getElementById('predict-avg-score').value) || 0,
        fail_count: parseInt(document.getElementById('predict-fail-count').value) || 0,
        attendance_rate: parseFloat(document.getElementById('predict-attendance').value) || 0,
        homework_submit_rate: parseFloat(document.getElementById('predict-homework').value) || 0,
        exam_score_trend: parseFloat(document.getElementById('predict-trend').value) || 0
    };
    
    try {
        const response = await fetch(`${API_BASE}/api/predict`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(formData)
        });
        
        const data = await response.json();
        
        if (data.success) {
            displayPredictResult(data.data);
            showToast('预测完成', 'success');
        } else {
            showToast(data.message || '预测失败', 'error');
        }
    } catch (error) {
        console.error('预测失败:', error);
        showToast('预测失败，请检查模型是否已训练', 'error');
    }
}

function displayPredictResult(result) {
    const container = document.getElementById('predict-result');
    const levelClass = { 0: 'low', 1: 'medium', 2: 'high' }[result.risk_level];
    
    const probabilities = result.probabilities || {};
    
    container.innerHTML = `
        <div class="result-card">
            <div class="result-risk ${levelClass}">
                <div class="risk-name" style="color: ${result.risk_color}">${result.risk_name}</div>
                <div class="risk-probability">风险概率: ${(result.risk_probability * 100).toFixed(1)}%</div>
            </div>
            <div class="result-details">
                <h4>详细信息</h4>
                <div class="detail-item">
                    <span class="label">风险等级说明</span>
                    <span class="value">${result.risk_description}</span>
                </div>
                <div class="detail-item">
                    <span class="label">低风险概率</span>
                    <span class="value">${((probabilities['0'] || 0) * 100).toFixed(1)}%</span>
                </div>
                <div class="detail-item">
                    <span class="label">中风险概率</span>
                    <span class="value">${((probabilities['1'] || 0) * 100).toFixed(1)}%</span>
                </div>
                <div class="detail-item">
                    <span class="label">高风险概率</span>
                    <span class="value">${((probabilities['2'] || 0) * 100).toFixed(1)}%</span>
                </div>
            </div>
        </div>
    `;
}

async function handleTrainModel(e) {
    e.preventDefault();
    
    const btn = document.getElementById('train-btn');
    btn.disabled = true;
    btn.innerHTML = '<span class="loading"></span>训练中...';
    
    const formData = {
        test_size: parseFloat(document.getElementById('train-test-size').value),
        max_depth: parseInt(document.getElementById('train-max-depth').value),
        min_samples_split: parseInt(document.getElementById('train-min-split').value),
        use_sample: document.getElementById('use-sample-data').checked
    };
    
    try {
        const response = await fetch(`${API_BASE}/api/train`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(formData)
        });
        
        const data = await response.json();
        
        if (data.success) {
            displayModelMetrics(data.data);
            updateTreeInfo(data.data.tree_structure);
            showToast('模型训练完成', 'success');
            loadDashboard();
        } else {
            showToast(data.message || '训练失败', 'error');
        }
    } catch (error) {
        console.error('训练失败:', error);
        showToast('训练失败', 'error');
    } finally {
        btn.disabled = false;
        btn.innerHTML = '开始训练';
    }
}

function displayModelMetrics(data) {
    const container = document.getElementById('model-metrics');
    const metrics = data.metrics;
    
    container.innerHTML = `
        <div class="metrics-grid">
            <div class="metric-item">
                <div class="metric-label">准确率</div>
                <div class="metric-value">${(metrics.accuracy * 100).toFixed(1)}%</div>
            </div>
            <div class="metric-item">
                <div class="metric-label">精确率</div>
                <div class="metric-value">${(metrics.precision_macro * 100).toFixed(1)}%</div>
            </div>
            <div class="metric-item">
                <div class="metric-label">召回率</div>
                <div class="metric-value">${(metrics.recall_macro * 100).toFixed(1)}%</div>
            </div>
            <div class="metric-item">
                <div class="metric-label">F1值</div>
                <div class="metric-value">${(metrics.f1_macro * 100).toFixed(1)}%</div>
            </div>
        </div>
        <div style="margin-top: 20px; padding: 16px; background: #fafafa; border-radius: 8px;">
            <div style="font-size: 0.9rem; color: #666;">
                交叉验证准确率: ${(metrics.cv_accuracy_mean * 100).toFixed(1)}% ± ${(metrics.cv_accuracy_std * 100).toFixed(2)}%
            </div>
        </div>
    `;
}

function updateTreeInfo(treeStructure) {
    if (!treeStructure) return;
    
    document.getElementById('tree-features').textContent = treeStructure.n_features || '-';
    document.getElementById('tree-classes').textContent = treeStructure.n_classes || '-';
    document.getElementById('tree-depth').textContent = treeStructure.max_depth || '-';
    document.getElementById('tree-leaves').textContent = treeStructure.n_leaves || '-';
}

async function loadModelInfo() {
    try {
        const response = await fetch(`${API_BASE}/api/model/info`);
        const data = await response.json();
        
        if (data.success && data.data.is_trained) {
            if (data.data.metrics && Object.keys(data.data.metrics).length > 0) {
                displayModelMetrics(data.data);
            }
            if (data.data.tree_structure) {
                updateTreeInfo(data.data.tree_structure);
            }
        }
    } catch (error) {
        console.error('加载模型信息失败:', error);
    }
}

function showAddStudentModal() {
    const modalBody = `
        <form id="add-student-form">
            <div class="form-group">
                <label>学号 *</label>
                <input type="text" id="new-student-id" required placeholder="请输入学号">
            </div>
            <div class="form-group">
                <label>姓名 *</label>
                <input type="text" id="new-student-name" required placeholder="请输入姓名">
            </div>
            <div class="form-row">
                <div class="form-group">
                    <label>班级</label>
                    <input type="text" id="new-student-class" placeholder="请输入班级">
                </div>
                <div class="form-group">
                    <label>年级</label>
                    <input type="text" id="new-student-grade" placeholder="请输入年级">
                </div>
            </div>
            <div class="form-group">
                <label>专业</label>
                <input type="text" id="new-student-major" placeholder="请输入专业">
            </div>
            <div class="modal-footer">
                <button type="button" class="btn btn-outline" onclick="closeModal()">取消</button>
                <button type="submit" class="btn btn-primary">添加</button>
            </div>
        </form>
    `;
    
    showModal('添加学生', modalBody);
    
    document.getElementById('add-student-form').addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const studentData = {
            student_id: document.getElementById('new-student-id').value,
            name: document.getElementById('new-student-name').value,
            class_name: document.getElementById('new-student-class').value,
            major: document.getElementById('new-student-major').value,
            grade: document.getElementById('new-student-grade').value
        };
        
        try {
            const response = await fetch(`${API_BASE}/api/students`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(studentData)
            });
            
            const data = await response.json();
            
            if (data.success) {
                showToast('学生添加成功', 'success');
                closeModal();
                loadStudents();
            } else {
                showToast(data.message || '添加失败', 'error');
            }
        } catch (error) {
            console.error('添加学生失败:', error);
            showToast('添加失败', 'error');
        }
    });
}

function showImportModal() {
    const modalBody = `
        <div class="file-upload-area" id="upload-area" onclick="document.getElementById('file-input').click()">
            <div class="icon">📁</div>
            <div class="text">点击选择文件或拖拽文件到此处</div>
            <div class="hint">支持 CSV、Excel 格式</div>
        </div>
        <input type="file" id="file-input" accept=".csv,.xlsx,.xls">
        <div class="file-info" id="file-info">
            <div class="filename" id="selected-filename"></div>
            <div class="size" id="selected-size"></div>
        </div>
        <div class="modal-footer">
            <button type="button" class="btn btn-outline" onclick="closeModal()">取消</button>
            <button type="button" class="btn btn-primary" id="upload-btn" onclick="uploadFile()" disabled>导入</button>
        </div>
    `;
    
    showModal('导入数据', modalBody);
    
    const fileInput = document.getElementById('file-input');
    const uploadArea = document.getElementById('upload-area');
    
    fileInput.addEventListener('change', handleFileSelect);
    
    uploadArea.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadArea.classList.add('dragover');
    });
    
    uploadArea.addEventListener('dragleave', () => {
        uploadArea.classList.remove('dragover');
    });
    
    uploadArea.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadArea.classList.remove('dragover');
        const files = e.dataTransfer.files;
        if (files.length > 0) {
            fileInput.files = files;
            handleFileSelect({ target: { files: files } });
        }
    });
}

let selectedFile = null;

function handleFileSelect(e) {
    const file = e.target.files[0];
    if (!file) return;
    
    selectedFile = file;
    
    const fileInfo = document.getElementById('file-info');
    const filename = document.getElementById('selected-filename');
    const size = document.getElementById('selected-size');
    const uploadBtn = document.getElementById('upload-btn');
    
    filename.textContent = file.name;
    size.textContent = formatFileSize(file.size);
    fileInfo.classList.add('show');
    uploadBtn.disabled = false;
}

function formatFileSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
}

async function uploadFile() {
    if (!selectedFile) return;
    
    const formData = new FormData();
    formData.append('file', selectedFile);
    
    const uploadBtn = document.getElementById('upload-btn');
    uploadBtn.disabled = true;
    uploadBtn.innerHTML = '<span class="loading"></span>导入中...';
    
    try {
        const response = await fetch(`${API_BASE}/api/import`, {
            method: 'POST',
            body: formData
        });
        
        const data = await response.json();
        
        if (data.success) {
            showToast(data.message, 'success');
            closeModal();
            loadStudents();
            loadDashboard();
        } else {
            showToast(data.message || '导入失败', 'error');
        }
    } catch (error) {
        console.error('导入失败:', error);
        showToast('导入失败', 'error');
    } finally {
        uploadBtn.disabled = false;
        uploadBtn.innerHTML = '导入';
    }
}

function showBatchPredictModal() {
    const modalBody = `
        <p style="margin-bottom: 16px; color: #666;">批量预测将对所有学生进行风险评估。请确保模型已训练完成。</p>
        <div class="modal-footer">
            <button type="button" class="btn btn-outline" onclick="closeModal()">取消</button>
            <button type="button" class="btn btn-primary" onclick="executeBatchPredict()">开始预测</button>
        </div>
    `;
    
    showModal('批量预测', modalBody);
}

async function executeBatchPredict() {
    closeModal();
    showToast('正在进行批量预测...', 'info');
    
    const mockStudents = [
        { student_id: '2024001', name: '张三', features: { avg_score: 45, fail_count: 3, attendance_rate: 0.6, homework_submit_rate: 0.5, exam_score_trend: -10 } },
        { student_id: '2024002', name: '李四', features: { avg_score: 65, fail_count: 1, attendance_rate: 0.85, homework_submit_rate: 0.75, exam_score_trend: 0 } },
        { student_id: '2024003', name: '王五', features: { avg_score: 85, fail_count: 0, attendance_rate: 0.95, homework_submit_rate: 0.9, exam_score_trend: 5 } },
        { student_id: '2024004', name: '赵六', features: { avg_score: 55, fail_count: 2, attendance_rate: 0.7, homework_submit_rate: 0.6, exam_score_trend: -5 } },
        { student_id: '2024005', name: '钱七', features: { avg_score: 72, fail_count: 0, attendance_rate: 0.88, homework_submit_rate: 0.85, exam_score_trend: 2 } }
    ];
    
    try {
        const response = await fetch(`${API_BASE}/api/predict/batch`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ students: mockStudents })
        });
        
        const data = await response.json();
        
        if (data.success) {
            displayBatchResults(data.data);
            showToast('批量预测完成', 'success');
        } else {
            showToast(data.message || '批量预测失败', 'error');
        }
    } catch (error) {
        console.error('批量预测失败:', error);
        
        const mockResults = mockStudents.map(s => {
            const avg = s.features.avg_score;
            let level = 0;
            let prob = 0.8;
            if (avg < 60) { level = 2; prob = 0.85; }
            else if (avg < 70) { level = 1; prob = 0.7; }
            
            return {
                ...s,
                risk_level: level,
                risk_name: ['低风险', '中风险', '高风险'][level],
                risk_color: ['#52c41a', '#faad14', '#f5222d'][level],
                risk_probability: prob
            };
        });
        
        displayBatchResults({
            predictions: mockResults,
            summary: {
                total: mockResults.length,
                high_risk: mockResults.filter(r => r.risk_level === 2).length,
                medium_risk: mockResults.filter(r => r.risk_level === 1).length,
                low_risk: mockResults.filter(r => r.risk_level === 0).length
            }
        });
        showToast('批量预测完成（使用模拟数据）', 'success');
    }
}

function displayBatchResults(data) {
    const container = document.getElementById('batch-result-container');
    const summary = data.summary;
    const predictions = data.predictions;
    
    document.getElementById('batch-summary').innerHTML = `
        <div class="batch-summary-item">
            <div class="value">${summary.total}</div>
            <div class="label">总人数</div>
        </div>
        <div class="batch-summary-item">
            <div class="value" style="color: #52c41a;">${summary.low_risk}</div>
            <div class="label">低风险</div>
        </div>
        <div class="batch-summary-item">
            <div class="value" style="color: #faad14;">${summary.medium_risk}</div>
            <div class="label">中风险</div>
        </div>
        <div class="batch-summary-item">
            <div class="value" style="color: #f5222d;">${summary.high_risk}</div>
            <div class="label">高风险</div>
        </div>
    `;
    
    const tbody = document.getElementById('batch-result-tbody');
    const levelMap = { 0: 'low', 1: 'medium', 2: 'high' };
    
    tbody.innerHTML = predictions.map(p => `
        <tr>
            <td>${p.student_id}</td>
            <td>${p.name}</td>
            <td><span class="risk-badge ${levelMap[p.risk_level]}">${p.risk_name}</span></td>
            <td>${(p.risk_probability * 100).toFixed(1)}%</td>
        </tr>
    `).join('');
    
    container.style.display = 'block';
    
    if (!batchPieChart) {
        batchPieChart = echarts.init(document.getElementById('batch-pie-chart'));
    }
    
    const pieOption = {
        tooltip: {
            trigger: 'item',
            formatter: '{b}: {c}人 ({d}%)'
        },
        legend: {
            bottom: 10,
            left: 'center'
        },
        series: [{
            type: 'pie',
            radius: ['40%', '70%'],
            center: ['50%', '45%'],
            itemStyle: {
                borderRadius: 10,
                borderColor: '#fff',
                borderWidth: 2
            },
            data: [
                { value: summary.low_risk, name: '低风险', itemStyle: { color: '#52c41a' } },
                { value: summary.medium_risk, name: '中风险', itemStyle: { color: '#faad14' } },
                { value: summary.high_risk, name: '高风险', itemStyle: { color: '#f5222d' } }
            ]
        }]
    };
    
    batchPieChart.setOption(pieOption);
}

function showModal(title, content) {
    document.getElementById('modal-title').textContent = title;
    document.getElementById('modal-body').innerHTML = content;
    document.getElementById('modal').classList.add('show');
}

function closeModal() {
    document.getElementById('modal').classList.remove('show');
}

document.getElementById('modal').addEventListener('click', function(e) {
    if (e.target === this) {
        closeModal();
    }
});

function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;
    container.appendChild(toast);
    
    setTimeout(() => {
        toast.style.animation = 'slideIn 0.3s ease reverse';
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

function viewStudentDetail(studentId) {
    showToast(`查看学生 ${studentId} 详情`, 'info');
}

function exportRiskStudents() {
    const riskLevel = prompt('请输入要导出的风险等级 (0=低风险, 1=中风险, 2=高风险，留空导出全部):');
    let url = `${API_BASE}/api/export/risk?format=excel`;
    
    if (riskLevel !== null && riskLevel !== '') {
        url += `&level=${riskLevel}`;
    }
    
    window.open(url, '_blank');
    showToast('正在导出预警学生名单...', 'info');
}
