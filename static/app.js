// State Management
let currentView = 'dashboard-view';
let workflows = [];
let activeWorkflowId = null;
let logPollInterval = null;

const PRESET_TEXTS = {
    scenario1: `Hi, I had a great chat with Sarah from Acme Corp today. They are interested in partner integration. Please summarize our discussion points, extract the follow-up tasks, draft a nice professional thank-you email to sarah@acme.com, and set a reminder in 7 days to follow up on the proposal status.`,
    
    scenario2: `Hey, our product site hedamo.com seems to be online but we need a structure check. Can you review hedamo.com, run whatever automated checks your prototype supports, and produce a short technical report outlining status and basic page elements?`,
    
    scenario3: `Please take care of the documentation and send it to everyone before the meeting.`
};

// DOM Elements
const viewSections = document.querySelectorAll('.view-section');
const navItems = document.querySelectorAll('.nav-item');
const viewTitle = document.getElementById('view-title');
const viewSubtitle = document.getElementById('view-subtitle');

// Initialize App
document.addEventListener('DOMContentLoaded', () => {
    setupNavigation();
    setupIntakeForm();
    setupSettingsForm();
    setupPresets();
    checkApiKeys();
    loadDashboardData();
    
    // Start background polling for logs and dashboard stats
    logPollInterval = setInterval(() => {
        pollLogs();
        updateStats();
    }, 3000);
    
    document.getElementById('clear-logs-btn').addEventListener('click', () => {
        document.getElementById('activity-logs-container').innerHTML = '<div class="terminal-line system">[SYSTEM] Terminal logs cleared.</div>';
    });
});

// Navigation Setup
function setupNavigation() {
    navItems.forEach(item => {
        item.addEventListener('click', (e) => {
            e.preventDefault();
            const target = item.getAttribute('data-target');
            switchView(target);
            
            navItems.forEach(n => n.classList.remove('active'));
            item.classList.add('active');
        });
    });
}

function switchView(viewId) {
    currentView = viewId;
    viewSections.forEach(section => {
        if (section.id === viewId) {
            section.classList.add('active');
        } else {
            section.classList.remove('active');
        }
    });
    
    // Update headers
    if (viewId === 'dashboard-view') {
        viewTitle.innerText = "Dashboard Overview";
        viewSubtitle.innerText = "Monitor and review automated agent workflows";
        loadDashboardData();
    } else if (viewId === 'intake-view') {
        viewTitle.innerText = "Work Intake Intake";
        viewSubtitle.innerText = "Submit unstructured text to process automation";
    } else if (viewId === 'workflows-view') {
        viewTitle.innerText = "All Workflows";
        viewSubtitle.innerText = "Deep dive into action details and manual verification steps";
        loadWorkflowsList();
    } else if (viewId === 'settings-view') {
        viewTitle.innerText = "Credentials Configurations";
        viewSubtitle.innerText = "Configure and manage LLM integrations";
        checkApiKeys();
    }
}

// Check API Keys status from backend
async function checkApiKeys() {
    try {
        const response = await fetch('/api/settings');
        const data = await response.json();
        
        const geminiDot = document.querySelector('#gemini-status .dot');
        const geminiText = document.getElementById('gemini-status');
        const openaiDot = document.querySelector('#openai-status .dot');
        const openaiText = document.getElementById('openai-status');
        const keysMissingAlert = document.getElementById('keys-missing-alert');
        
        if (data.gemini_api_key_configured) {
            geminiDot.className = "dot success";
            geminiText.innerHTML = '<span class="dot success"></span> Gemini: Active';
        } else {
            geminiDot.className = "dot error";
            geminiText.innerHTML = '<span class="dot error"></span> Gemini: Missing';
        }
        
        if (data.openai_api_key_configured) {
            openaiDot.className = "dot success";
            openaiText.innerHTML = '<span class="dot success"></span> OpenAI: Active';
        } else {
            openaiDot.className = "dot error";
            openaiText.innerHTML = '<span class="dot error"></span> OpenAI: Missing';
        }
        
        if (!data.gemini_api_key_configured && !data.openai_api_key_configured) {
            if (keysMissingAlert) keysMissingAlert.style.display = 'block';
        } else {
            if (keysMissingAlert) keysMissingAlert.style.display = 'none';
        }
    } catch (err) {
        console.error("Failed to check API status", err);
    }
}

// Presets Handling
function setupPresets() {
    document.getElementById('preset-scenario-1').addEventListener('click', () => {
        document.getElementById('intake-text').value = PRESET_TEXTS.scenario1;
        appendTerminalLog("Loaded preset scenario 1: Routine Business Work", "system");
    });
    
    document.getElementById('preset-scenario-2').addEventListener('click', () => {
        document.getElementById('intake-text').value = PRESET_TEXTS.scenario2;
        appendTerminalLog("Loaded preset scenario 2: Product / Website Work", "system");
    });
    
    document.getElementById('preset-scenario-3').addEventListener('click', () => {
        document.getElementById('intake-text').value = PRESET_TEXTS.scenario3;
        appendTerminalLog("Loaded preset scenario 3: Ambiguous Request", "system");
    });
}

// Submit Unstructured Intake Form
function setupIntakeForm() {
    const form = document.getElementById('intake-form');
    const submitBtn = document.getElementById('submit-intake-btn');
    const spinner = document.getElementById('submit-spinner');
    
    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const text = document.getElementById('intake-text').value.strip ? document.getElementById('intake-text').value.strip() : document.getElementById('intake-text').value;
        if (!text) return;
        
        submitBtn.disabled = true;
        spinner.style.display = 'inline-block';
        appendTerminalLog("Submitting new unstructured work text to AI processor...", "system");
        
        try {
            const response = await fetch('/api/intake', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ text })
            });
            
            if (!response.ok) {
                const errData = await response.json();
                throw new Error(errData.detail || "Server error occurred");
            }
            
            const data = await response.json();
            appendTerminalLog(`Successfully parsed intake. Created Case #${data.request.id}: "${data.interpretation.title}"`, "success");
            
            // Prefill detail view and shift view to workflows
            activeWorkflowId = data.request.id;
            form.reset();
            switchView('workflows-view');
            loadWorkflowsList();
            
        } catch (err) {
            console.error("Intake submission failed", err);
            appendTerminalLog(`ERROR: Intake processing failed - ${err.message}`, "error");
            alert(`Intake processing failed: ${err.message}`);
        } finally {
            submitBtn.disabled = false;
            spinner.style.display = 'none';
        }
    });
}

// Settings form
function setupSettingsForm() {
    const form = document.getElementById('settings-form');
    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const geminiVal = document.getElementById('gemini-key-input').value.trim();
        const openaiVal = document.getElementById('openai-key-input').value.trim();
        
        const payload = {};
        if (geminiVal) payload.gemini_api_key = geminiVal;
        if (openaiVal) payload.openai_api_key = openaiVal;
        
        if (Object.keys(payload).length === 0) {
            alert("Please input at least one key to save.");
            return;
        }
        
        try {
            const response = await fetch('/api/settings', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            const data = await response.json();
            alert("API Configurations saved successfully!");
            form.reset();
            checkApiKeys();
            appendTerminalLog("API keys updated and loaded by agent backend.", "system");
        } catch (err) {
            console.error("Failed to save settings", err);
            alert("Failed to save settings: " + err.message);
        }
    });
}

// Stats & Logs Dashboard
async function loadDashboardData() {
    updateStats();
    pollLogs();
    
    // Load recent workflows in the table
    try {
        const response = await fetch('/api/workflows');
        const data = await response.json();
        const tbody = document.getElementById('recent-workflows-body');
        
        if (!data || data.length === 0) {
            tbody.innerHTML = `<tr><td colspan="6" class="text-center">No workflows submitted yet. Go to 'New Intake' to begin.</td></tr>`;
            return;
        }
        
        tbody.innerHTML = '';
        data.slice(0, 5).forEach(wf => {
            const row = document.createElement('tr');
            row.className = "clickable-row";
            row.addEventListener('click', () => {
                activeWorkflowId = wf.id;
                switchView('workflows-view');
            });
            
            const badgeClass = wf.status.toLowerCase();
            const priorityClass = wf.priority.toLowerCase();
            
            row.innerHTML = `
                <td>#${wf.id}</td>
                <td><strong>${wf.title}</strong></td>
                <td><span class="badge ${priorityClass}">${wf.priority}</span></td>
                <td>${wf.deadline || 'None'}</td>
                <td><span class="badge ${badgeClass}">${wf.status.toUpperCase()}</span></td>
                <td><button class="btn btn-sm btn-outline">Details</button></td>
            `;
            tbody.appendChild(row);
        });
    } catch (err) {
        console.error("Failed to load recent workflows", err);
    }
}

async function updateStats() {
    try {
        const response = await fetch('/api/workflows');
        const data = await response.json();
        
        let review = 0;
        let completed = 0;
        let failed = 0;
        
        data.forEach(wf => {
            if (wf.status === 'review') review++;
            else if (wf.status === 'completed') completed++;
            else if (wf.status === 'failed') failed++;
        });
        
        document.getElementById('stat-total').innerText = data.length;
        document.getElementById('stat-review').innerText = review;
        document.getElementById('stat-completed').innerText = completed;
        document.getElementById('stat-failed').innerText = failed;
    } catch (err) {
        console.error("Stats fetch error", err);
    }
}

let lastLogId = 0;
async function pollLogs() {
    try {
        const response = await fetch('/api/logs');
        const logs = await response.json();
        
        const container = document.getElementById('activity-logs-container');
        if (!container) return;
        
        // Reverse array to append oldest-to-newest that are new
        const newLogs = logs.filter(l => l.id > lastLogId).reverse();
        
        newLogs.forEach(l => {
            const line = document.createElement('div');
            line.className = `terminal-line ${l.level.toLowerCase()}`;
            line.innerHTML = `[${formatTime(l.timestamp)}] [${l.level.toUpperCase()}] ${l.message}`;
            container.appendChild(line);
            lastLogId = Math.max(lastLogId, l.id);
        });
        
        if (newLogs.length > 0) {
            container.scrollTop = container.scrollHeight;
        }
    } catch (err) {
        console.error("Logs fetching error", err);
    }
}

function appendTerminalLog(message, level = "info") {
    const container = document.getElementById('activity-logs-container');
    if (!container) return;
    const line = document.createElement('div');
    line.className = `terminal-line ${level}`;
    line.innerHTML = `[${formatTime(new Date())}] [${level.toUpperCase()}] ${message}`;
    container.appendChild(line);
    container.scrollTop = container.scrollHeight;
}

// Workflows Listing & Details View
async function loadWorkflowsList() {
    try {
        const response = await fetch('/api/workflows');
        const data = await response.json();
        workflows = data;
        
        const listContainer = document.getElementById('workflows-list');
        listContainer.innerHTML = '';
        
        if (data.length === 0) {
            listContainer.innerHTML = '<p class="text-center p-4 text-muted">No cases found</p>';
            return;
        }
        
        data.forEach(wf => {
            const item = document.createElement('div');
            item.className = `workflow-list-item ${activeWorkflowId === wf.id ? 'active' : ''}`;
            item.addEventListener('click', () => {
                activeWorkflowId = wf.id;
                document.querySelectorAll('.workflow-list-item').forEach(el => el.classList.remove('active'));
                item.classList.add('active');
                loadWorkflowDetail(wf.id);
            });
            
            const badgeClass = wf.status.toLowerCase();
            const dateStr = new Date(wf.created_at).toLocaleDateString();
            
            item.innerHTML = `
                <div class="w-item-header">
                    <h4>${wf.title}</h4>
                    <span class="badge ${badgeClass}">${wf.status}</span>
                </div>
                <div class="w-item-body">${wf.original_text}</div>
                <div class="w-item-footer">
                    <span>#Case ${wf.id}</span>
                    <span>${dateStr}</span>
                </div>
            `;
            listContainer.appendChild(item);
        });
        
        // Search trigger
        document.getElementById('workflow-search').addEventListener('input', (e) => {
            const term = e.target.value.toLowerCase();
            document.querySelectorAll('.workflow-list-item').forEach(el => {
                const title = el.querySelector('h4').innerText.toLowerCase();
                const body = el.querySelector('.w-item-body').innerText.toLowerCase();
                if (title.includes(term) || body.includes(term)) {
                    el.style.display = 'block';
                } else {
                    el.style.display = 'none';
                }
            });
        });
        
        // Automatically load detail if workflow matches active ID
        if (activeWorkflowId) {
            loadWorkflowDetail(activeWorkflowId);
        } else if (data.length > 0) {
            activeWorkflowId = data[0].id;
            // Highlight first item
            listContainer.firstChild.classList.add('active');
            loadWorkflowDetail(activeWorkflowId);
        }
    } catch (err) {
        console.error("Failed to load workflows list", err);
    }
}

async function loadWorkflowDetail(id) {
    const pane = document.getElementById('workflow-detail');
    pane.innerHTML = `
        <div class="empty-detail-state">
            <div class="spinner" style="display: inline-block; width: 40px; height: 40px;"></div>
            <h3>Loading details for Case #${id}...</h3>
        </div>
    `;
    
    try {
        const response = await fetch(`/api/workflows/${id}`);
        const wf = await response.json();
        
        const req = wf.request;
        const interp = wf.interpretation;
        const actions = wf.actions;
        const logs = wf.logs;
        
        // Compute tags
        const pClass = interp.priority.toLowerCase();
        
        let detailHtml = `
            <div class="detail-header" style="display:flex; justify-content:space-between; align-items:center; margin-bottom:24px;">
                <div>
                    <h2>${interp.title}</h2>
                    <p style="color:var(--text-secondary)">Case Reference ID: #${req.id} | Created: ${new Date(req.created_at).toLocaleString()}</p>
                </div>
                <span class="badge ${req.status.toLowerCase()}" style="font-size:14px; padding:6px 14px;">${req.status.toUpperCase()}</span>
            </div>
            
            <div class="detail-section">
                <h3>1. Unstructured Intake Text</h3>
                <div class="original-text-box">${escapeHtml(req.original_text)}</div>
            </div>
            
            <div class="detail-section">
                <h3>2. AI Structure Extract</h3>
                <div class="meta-info-grid">
                    <div class="meta-field">
                        <div class="meta-field-label">Priority</div>
                        <div class="meta-field-value"><span class="badge ${pClass}">${interp.priority.toUpperCase()}</span></div>
                    </div>
                    <div class="meta-field">
                        <div class="meta-field-label">Detected Deadline</div>
                        <div class="meta-field-value" style="color: var(--color-warning)">${interp.deadline || 'None'}</div>
                    </div>
                    <div class="meta-field">
                        <div class="meta-field-label">Uptime Check URL</div>
                        <div class="meta-field-value" style="font-family:var(--font-mono); font-size:12px;">
                            ${extractWebsiteUrl(req.original_text) || 'N/A'}
                        </div>
                    </div>
                </div>
                
                <div class="analysis-notes-grid">
                    <div class="note-box info-box">
                        <div class="note-title">AI Intent Summary</div>
                        <div class="note-body">${interp.summary}</div>
                    </div>
        `;
        
        // Show missing information alert box if present
        if (interp.missing_information && interp.missing_information.toLowerCase() !== 'none') {
            detailHtml += `
                <div class="note-box warning-box">
                    <div class="note-title">⚠️ Flags: Missing Information Required</div>
                    <div class="note-body" style="font-weight: 500;">
                        ${interp.missing_information}
                    </div>
                    
                    <!-- Clarification Form -->
                    <div style="margin-top: 14px; padding-top:14px; border-top: 1px dashed rgba(245,158,11,0.3)">
                        <h4 style="font-size:12px; margin-bottom:8px;">Submit Missing Clarifications</h4>
                        <div style="display:flex; gap:8px;">
                            <input type="text" id="clarification-input" class="form-control" style="flex-grow:1; font-size:13px; padding:6px 12px;" placeholder="Provide missing recipients, file names, or times...">
                            <button class="btn btn-warning btn-sm" onclick="submitClarification(${req.id})">Provide</button>
                        </div>
                    </div>
                </div>
            `;
        }
        
        detailHtml += `
                    <div class="note-box success-box">
                        <div class="note-title">Automation & Confirmations</div>
                        <div class="note-body">
                            <strong>Automation Path:</strong> ${interp.automation_potential}<br>
                            <strong>Human Review Path:</strong> ${interp.human_confirmation_needed}
                        </div>
                    </div>
                </div>
            </div>
            
            <div class="detail-section">
                <h3>3. Generated Execution Plan (Actions)</h3>
                <div class="action-items-timeline">
        `;
        
        // Render Action cards
        actions.forEach(action => {
            const routingBadge = getRoutingBadge(action.routing);
            const statusBadge = getStatusBadge(action.status);
            const isPending = action.status === 'pending' || action.status === 'failed';
            const requiresConfirmation = action.routing === 'review';
            
            detailHtml += `
                <div class="action-card" id="action-card-${action.id}">
                    <div class="action-header">
                        <div class="action-title">
                            <span style="font-size:16px;">⚡</span>
                            <h4>${action.title}</h4>
                            ${routingBadge}
                        </div>
                        ${statusBadge}
                    </div>
                    <div class="action-reason">
                        <strong>Planning Route Decision:</strong> ${action.reason}
                    </div>
                    
                    ${action.tool_name ? `
                        <div style="margin-bottom:12px;">
                            <span class="tool-details-tag">Tool: ${action.tool_name}</span>
                        </div>
                    ` : ''}
                    
                    <!-- Human in the Loop Control Buttons -->
                    ${isPending ? `
                        <div class="action-controls">
                            <button class="btn btn-sm btn-success" onclick="approveAction(${action.id})">
                                ✓ Approve & Run
                            </button>
                            <button class="btn btn-sm btn-danger" onclick="rejectAction(${action.id})">
                                ✗ Reject
                            </button>
                            <button class="btn btn-sm btn-outline" onclick="openEditModal(${action.id}, '${action.tool_name}', ${JSON.stringify(action.tool_args).replace(/"/g, '&quot;')})">
                                ⚙ Edit Args
                            </button>
                        </div>
                    ` : ''}
                    
                    <!-- Tool Output rendering -->
                    ${action.tool_output ? `
                        <div class="action-output-box">
                            <h5>Execution Outputs</h5>
                            <div class="action-output-content">
                                ${formatToolOutput(action.tool_name, action.tool_output)}
                            </div>
                        </div>
                    ` : ''}
                </div>
            `;
        });
        
        detailHtml += `
                </div>
            </div>
        `;
        
        pane.innerHTML = detailHtml;
        
    } catch (err) {
        console.error("Failed to load details for case", err);
        pane.innerHTML = `
            <div class="empty-detail-state">
                <div class="empty-icon">❌</div>
                <h3>Failed to load workflow data</h3>
                <p>${err.message}</p>
            </div>
        `;
    }
}

// Submit clarification for ambiguous requests
async function submitClarification(requestId) {
    const textInput = document.getElementById('clarification-input');
    const note = textInput.value.trim();
    if (!note) return;
    
    appendTerminalLog(`Providing clarifications for Case #${requestId}: "${note}"`, "system");
    try {
        const response = await fetch('/api/intake', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text: `[CLARIFICATION SUBMISSION FOR CASE #${requestId}]: ${note}` })
        });
        
        if (!response.ok) throw new Error("Clarification processing failed");
        
        alert("Clarification submitted. An auxiliary sub-workflow was created to track execution.");
        textInput.value = '';
        loadWorkflowsList();
    } catch (err) {
        alert("Failed to submit clarification: " + err.message);
    }
}

// Action interactions
async function approveAction(actionId) {
    appendTerminalLog(`Approving Action #${actionId}...`, "system");
    try {
        const response = await fetch(`/api/actions/${actionId}/approve`, { method: 'POST' });
        if (!response.ok) throw new Error("Approval request failed");
        
        appendTerminalLog(`Action #${actionId} approved and run successfully.`, "success");
        loadWorkflowDetail(activeWorkflowId);
        loadWorkflowsList();
    } catch (err) {
        alert("Failed to approve action: " + err.message);
        appendTerminalLog(`ERROR: Action #${actionId} execution failed: ${err.message}`, "error");
    }
}

async function rejectAction(actionId) {
    if (!confirm("Are you sure you want to reject and cancel this action?")) return;
    appendTerminalLog(`Rejecting Action #${actionId}...`, "warning");
    try {
        const response = await fetch(`/api/actions/${actionId}/reject`, { method: 'POST' });
        if (!response.ok) throw new Error("Rejection request failed");
        
        appendTerminalLog(`Action #${actionId} has been rejected/cancelled.`, "warning");
        loadWorkflowDetail(activeWorkflowId);
        loadWorkflowsList();
    } catch (err) {
        alert("Failed to reject action: " + err.message);
    }
}

// Edit Modal Handling
const editModal = document.getElementById('edit-args-modal');
const argsContainer = document.getElementById('args-fields-container');
const editActionIdInput = document.getElementById('edit-action-id');

function openEditModal(actionId, toolName, toolArgs) {
    editActionIdInput.value = actionId;
    argsContainer.innerHTML = '';
    
    // Generate input forms based on tool type
    if (toolName === 'draft_communication') {
        argsContainer.innerHTML = `
            <div class="form-group">
                <label>Recipient</label>
                <input type="text" id="arg-recipient" class="form-control" value="${escapeHtml(toolArgs.recipient || '')}" required>
            </div>
            <div class="form-group">
                <label>Subject</label>
                <input type="text" id="arg-subject" class="form-control" value="${escapeHtml(toolArgs.subject || '')}" required>
            </div>
            <div class="form-group">
                <label>Purpose</label>
                <textarea id="arg-purpose" rows="4" class="form-control" required>${escapeHtml(toolArgs.purpose || '')}</textarea>
            </div>
            <div class="form-group">
                <label>Tone</label>
                <select id="arg-tone" class="form-control">
                    <option value="professional" ${toolArgs.tone === 'professional' ? 'selected' : ''}>Professional</option>
                    <option value="casual" ${toolArgs.tone === 'casual' ? 'selected' : ''}>Casual</option>
                    <option value="urgent" ${toolArgs.tone === 'urgent' ? 'selected' : ''}>Urgent</option>
                </select>
            </div>
        `;
    } else if (toolName === 'run_website_check') {
        argsContainer.innerHTML = `
            <div class="form-group">
                <label>Target URL</label>
                <input type="text" id="arg-url" class="form-control" value="${escapeHtml(toolArgs.url || '')}" required>
            </div>
        `;
    } else if (toolName === 'create_task_record') {
        argsContainer.innerHTML = `
            <div class="form-group">
                <label>Task Title</label>
                <input type="text" id="arg-title" class="form-control" value="${escapeHtml(toolArgs.title || '')}" required>
            </div>
            <div class="form-group">
                <label>Description</label>
                <textarea id="arg-description" rows="3" class="form-control">${escapeHtml(toolArgs.description || '')}</textarea>
            </div>
            <div class="form-group">
                <label>Assignee</label>
                <input type="text" id="arg-assignee" class="form-control" value="${escapeHtml(toolArgs.assignee || '')}" required>
            </div>
            <div class="form-group">
                <label>Priority</label>
                <select id="arg-priority" class="form-control">
                    <option value="low" ${toolArgs.priority === 'low' ? 'selected' : ''}>Low</option>
                    <option value="medium" ${toolArgs.priority === 'medium' ? 'selected' : ''}>Medium</option>
                    <option value="high" ${toolArgs.priority === 'high' ? 'selected' : ''}>High</option>
                    <option value="critical" ${toolArgs.priority === 'critical' ? 'selected' : ''}>Critical</option>
                </select>
            </div>
        `;
    } else {
        // Fallback for custom or empty tool arguments
        argsContainer.innerHTML = `
            <div class="form-group">
                <label>Raw JSON Tool Arguments</label>
                <textarea id="arg-raw-json" rows="6" class="form-control" required>${escapeHtml(JSON.stringify(toolArgs, null, 2))}</textarea>
            </div>
        `;
    }
    
    editModal.classList.add('active');
}

// Modal closing triggers
document.getElementById('close-modal-btn').addEventListener('click', closeModal);
document.getElementById('cancel-modal-btn').addEventListener('click', closeModal);
function closeModal() {
    editModal.classList.remove('active');
}

// Save & Execute edited actions
document.getElementById('edit-args-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const actionId = editActionIdInput.value;
    const action = workflows.find(w => w.id === activeWorkflowId); // fallback query
    
    let toolArgs = {};
    
    // Gather fields dynamically
    if (document.getElementById('arg-recipient')) {
        toolArgs = {
            recipient: document.getElementById('arg-recipient').value,
            subject: document.getElementById('arg-subject').value,
            purpose: document.getElementById('arg-purpose').value,
            tone: document.getElementById('arg-tone').value
        };
    } else if (document.getElementById('arg-url')) {
        toolArgs = {
            url: document.getElementById('arg-url').value
        };
    } else if (document.getElementById('arg-title')) {
        toolArgs = {
            title: document.getElementById('arg-title').value,
            description: document.getElementById('arg-description').value,
            assignee: document.getElementById('arg-assignee').value,
            priority: document.getElementById('arg-priority').value
        };
    } else if (document.getElementById('arg-raw-json')) {
        try {
            toolArgs = JSON.parse(document.getElementById('arg-raw-json').value);
        } catch (err) {
            alert("Invalid JSON format in arguments.");
            return;
        }
    }
    
    closeModal();
    appendTerminalLog(`Executing Action #${actionId} with updated arguments...`, "system");
    
    try {
        const response = await fetch(`/api/actions/${actionId}/edit`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ tool_args: toolArgs })
        });
        
        if (!response.ok) throw new Error("Failed to edit and run action");
        
        appendTerminalLog(`Action #${actionId} successfully updated and executed.`, "success");
        loadWorkflowDetail(activeWorkflowId);
        loadWorkflowsList();
    } catch (err) {
        alert("Failed to run action: " + err.message);
        appendTerminalLog(`ERROR: Action #${actionId} execution failed: ${err.message}`, "error");
    }
});

// Utility Renderers
function formatToolOutput(toolName, output) {
    if (!output) return "*No output*";
    
    if (toolName === 'run_website_check') {
        // Output website check reports cleanly as styled paragraphs
        return `<pre style="font-family:var(--font-sans); white-space:pre-wrap; background:transparent; padding:0; border:none; color:inherit;">${escapeHtml(output)}</pre>`;
    }
    
    if (toolName === 'draft_communication') {
        const escaped = escapeHtml(output);
        return `
            <div style="background:rgba(255,255,255,0.02); padding:12px; border-radius:4px; font-family:var(--font-sans); margin-bottom:8px; border:1px solid rgba(255,255,255,0.05)">
                ${escaped.replace(/\n/g, '<br>')}
            </div>
            <button class="btn btn-sm btn-outline" onclick="copyTextToClipboard(\`${output.replace(/`/g, '\\`').replace(/\$/g, '\\$')}\`)">📋 Copy Draft</button>
        `;
    }
    
    if (toolName === 'generate_markdown_brief') {
        // Find path
        const match = output.match(/briefs\/[a-zA-Z0-9_\-\.]+\.md/);
        const filename = match ? match[0] : '';
        return `
            <div>${escapeHtml(output)}</div>
            ${filename ? `<div style="margin-top:10px;"><a href="/${filename}" target="_blank" class="btn btn-sm btn-outline">🌐 Open generated file</a></div>` : ''}
        `;
    }
    
    return `<pre>${escapeHtml(output)}</pre>`;
}

function copyTextToClipboard(text) {
    navigator.clipboard.writeText(text).then(() => {
        alert("Text copied to clipboard!");
    }).catch(err => {
        alert("Failed to copy: " + err);
    });
}

function getRoutingBadge(routing) {
    switch (routing) {
        case 'automatic':
            return '<span class="badge completed" style="font-size: 10px; margin-left:8px;">🤖 Automatic</span>';
        case 'review':
            return '<span class="badge review" style="font-size: 10px; margin-left:8px;">👀 Requires Review</span>';
        case 'cannot_execute':
            return '<span class="badge failed" style="font-size: 10px; margin-left:8px;">⚠️ Cannot Execute</span>';
        case 'clarification':
            return '<span class="badge pending" style="font-size: 10px; margin-left:8px;">❓ Needs Clarification</span>';
        default:
            return `<span class="badge pending" style="font-size: 10px; margin-left:8px;">${routing}</span>`;
    }
}

function getStatusBadge(status) {
    const name = status.toUpperCase();
    return `<span class="badge ${status.toLowerCase()}">${name}</span>`;
}

function formatTime(timestamp) {
    const d = new Date(timestamp);
    const h = String(d.getHours()).padStart(2, '0');
    const m = String(d.getMinutes()).padStart(2, '0');
    const s = String(d.getSeconds()).padStart(2, '0');
    return `${h}:${m}:${s}`;
}

function escapeHtml(text) {
    if (!text) return '';
    return text
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

function extractWebsiteUrl(text) {
    // Basic url extraction helper
    const match = text.match(/([a-zA-Z0-9-]+\.[a-zA-Z0-9-]+(\.[a-zA-Z0-9-]+)*)/);
    return match ? match[0] : null;
}
