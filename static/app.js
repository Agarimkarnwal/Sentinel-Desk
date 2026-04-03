const terminalBody = document.getElementById('terminal-output');
const statusIndicator = document.getElementById('status-indicator');

let isRunning = false;
let pausedLogStream = null;

function processLogLines(lines, index, callback) {
    if (index >= lines.length) {
        if (callback) callback();
        return;
    }

    const line = lines[index] + '\n';
    
    // HITL Interception Point
    if (line.includes('[HITL_REQUIREMENT]')) {
        document.getElementById('hitl-overlay').classList.remove('hidden');
        pausedLogStream = () => {
            document.getElementById('hitl-overlay').classList.add('hidden');
            terminalBody.innerHTML += `<span class="log-sys">[System] Human Administrator authorized execution. Resuming pipeline...</span>\n`;
            processLogLines(lines, index + 1, callback);
        };
        return; // Pause the stack here
    }

    let formattedLine = line;

    // Syntax Highlighting based on known python log tags
    if (line.includes('====')) {
        formattedLine = `<span class="log-hdr">${line}</span>`;
    } else if (line.includes('[System]') || line.includes('[PolicyLoader]') || line.includes('[HITL')) {
        formattedLine = `<span class="log-sys">${line}</span>`;
    } else if (line.includes('>>')) {
        formattedLine = `<span class="log-sub">${line}</span>`;
    } else if (line.includes('| AGENT:')) {
        formattedLine = line.replace(/\| AGENT: (\w+) \|/, `| AGENT: <span class="log-agent">$1</span> |`);
        if (line.includes('BLOCKED')) {
             formattedLine = `<span style="color: #ff5f56">${formattedLine}</span>`;
        }
    } else if (line.includes('STOPPED') || line.includes('Error')) {
        formattedLine = `<span class="log-err">${line}</span>`;
    }

    terminalBody.innerHTML += formattedLine;
    terminalBody.scrollTop = terminalBody.scrollHeight;
    
    let delay = 20 + Math.random() * 80;
    if (line.includes('>>')) delay = 500;

    setTimeout(() => {
        processLogLines(lines, index + 1, callback);
    }, delay);
}

function approveHitl() {
    if (pausedLogStream) pausedLogStream();
}

function rejectHitl() {
    document.getElementById('hitl-overlay').classList.add('hidden');
    terminalBody.innerHTML += `<span class="log-err">[System] Human Administrator REJECTED the trade. Pipeline terminated.</span>\n`;
    finishScenario(document.querySelector('.scenario-card.running'));
}

async function runScenario(id) {
    if (isRunning) return;
    
    const btn = document.getElementById(`btn-${id}`);
    
    isRunning = true;
    btn.classList.add('running');
    statusIndicator.textContent = 'EXECUTING...';
    statusIndicator.className = 'status-indicator loading blink';
    
    terminalBody.innerHTML = `[System] Initializing Scenario 00${id}... \n`;
    
    try {
        const response = await fetch(`/api/run/${id}`);
        const data = await response.json();
        
        terminalBody.innerHTML += `[System] LLM Handshake established. Payload routing active.\n`;
        terminalBody.innerHTML += `-`.repeat(50) + `\n\n`;

        if(data.output) {
            const rawLines = data.output.split('\n');
            processLogLines(rawLines, 0, () => {
                finishScenario(btn);
            });
        }
    } catch (e) {
        terminalBody.innerHTML += `<span class="log-err">[CRITICAL ERROR] Connection to AI Execution Core severed.<br>${e}</span>`;
        finishScenario(btn);
    }
}

function finishScenario(btn) {
    isRunning = false;
    if(btn) btn.classList.remove('running');
    statusIndicator.textContent = 'DONE';
    statusIndicator.className = 'status-indicator done';
    
    terminalBody.innerHTML += `\n[System] Execution terminated securely.\n`;
    terminalBody.scrollTop = terminalBody.scrollHeight;
    
    // Auto refresh audit log
    fetchAudit();
}

// Stretch Goal Functions:
async function fetchPolicy() {
    const res = await fetch('/api/policy');
    const data = await res.json();
    document.getElementById('policy-editor').value = data.content;
}

async function savePolicy() {
    const content = document.getElementById('policy-editor').value;
    const btn = document.querySelector('.btn-save');
    btn.textContent = "Saving...";
    
    await fetch('/api/policy', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ content })
    });
    
    setTimeout(() => { btn.textContent = "Save Changes"; }, 500);
}

async function fetchAudit() {
    const res = await fetch('/api/audit');
    const logs = await res.json();
    
    const tbody = document.getElementById('audit-body');
    tbody.innerHTML = '';
    
    logs.forEach(log => {
        let statusClass = log.result === 'ALLOWED' ? 'log-sys' : 'log-err';
        tbody.innerHTML += `
            <tr>
                <td>${log.timestamp.split('T')[1].replace('Z','')}</td>
                <td class="log-agent">${log.agent_name}</td>
                <td>${log.action_type}</td>
                <td class="${statusClass}">${log.result}</td>
                <td style="color:#aaa">${log.reason}</td>
            </tr>
        `;
    });
}

// Initial load
fetchPolicy();
fetchAudit();
