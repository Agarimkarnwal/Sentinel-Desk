/**
 * Sentinel Desk Dashboard Logic
 * High-fidelity interaction for ARMORIQ x OPENCLAW hackathon.
 */

const terminalBody = document.getElementById('terminal-output');
const statusIndicator = document.getElementById('status-indicator');
const auditBody = document.getElementById('audit-body');

let isRunning = false;

// Initialize: Clear static demo entries from dashboard.html
if (terminalBody) terminalBody.innerHTML = '';

// ── Scenario Execution ───────────────────────────────────────────────────────

async function runScenario(id) {
    if (isRunning) return;
    
    const btnId = `btn-scenario-${id}`;
    isRunning = true;
    
    if (statusIndicator) {
        statusIndicator.textContent = 'EXECUTING...';
        statusIndicator.classList.add('loading', 'blink');
    }
    
    // Clear terminal and show initialization
    terminalBody.innerHTML = `
        <div class="flex items-center gap-2 text-primary/60 italic text-xs mb-4">
            <span class="material-symbols-outlined text-xs">sync</span>
            Initializing Secure LLM Execution Context (OpenClaw v2.4)...
        </div>
    `;
    
    try {
        const response = await fetch(`/api/scenario/${id}`, { method: 'POST' });
        const data = await response.json();
        
        terminalBody.innerHTML += `
            <div class="flex items-center gap-2 text-emerald-400/80 text-xs mb-4">
                <span class="material-symbols-outlined text-xs">verified_user</span>
                Handshake Established. ArmorClaw Intent Middleware Active.
            </div>
        `;

        // Execution usually takes ~8-10 seconds in the simulation
        setTimeout(() => finishScenario(), 10000);
    } catch (e) {
        terminalBody.innerHTML += `
            <div class="p-4 bg-error-container/20 border-l-2 border-error text-error text-xs mb-4">
                [CRITICAL ERROR] Connection to AI Execution Core severed.<br>${e}
            </div>
        `;
        finishScenario();
    }
}

function finishScenario() {
    isRunning = false;
    if (statusIndicator) {
        statusIndicator.textContent = 'IDLE';
        statusIndicator.classList.remove('loading', 'blink');
    }
    terminalBody.innerHTML += `
        <div class="flex items-center gap-2 text-primary/60 italic text-xs mt-6 opacity-50">
            <span class="material-symbols-outlined text-xs">done_all</span>
            Agent session terminated securely.
        </div>
    `;
}

// ── Audit Trail & Policy ────────────────────────────────────────────────────

async function fetchPolicy() {
    const res = await fetch('/api/policy');
    const data = await res.json();
    const editor = document.getElementById('policy-editor');
    if (editor) editor.value = data.content;
}

async function fetchAudit() {
    const res = await fetch('/api/audit');
    const logs = await res.json();
    if (!auditBody) return;
    
    auditBody.innerHTML = logs.map(log => {
        const statusClass = log.result === 'ALLOWED' ? 'text-emerald-400' : 'text-error';
        return `
            <tr class="border-b border-outline-variant/10 hover:bg-surface-container-highest/20 transition-colors">
                <td class="py-3 font-label text-[10px] text-on-surface-variant">${log.timestamp.split('T')[1].replace('Z','')}</td>
                <td class="py-3 font-headline font-bold text-xs text-primary">${log.agent}</td>
                <td class="py-3 font-label text-[10px] text-on-surface/80 uppercase">${log.action}</td>
                <td class="py-3 font-headline font-bold text-xs ${statusClass}">${log.result}</td>
                <td class="py-3 text-[10px] text-on-surface/60">${log.reason}</td>
            </tr>
        `;
    }).join('');
}

// ── SSE Live Streaming ──────────────────────────────────────────────────────

function setupSSE() {
    console.log("[SSE] Initializing EventSource connection at /api/stream");
    const evtSource = new EventSource('/api/stream');

    evtSource.onopen = () => console.log("[SSE] Connection established");
    evtSource.onerror = (e) => console.error("[SSE] Connection lost or failed", e);

    evtSource.onmessage = function(event) {
        if (!terminalBody) return;
        try {
            const data = JSON.parse(event.data);
            if (data.type === 'ping') return;
            
            const isAllowed = data.result === 'ALLOWED';
            const agentColor = data.agent.includes('Analyst') ? 'primary-container' : 
                              data.agent.includes('Risk') ? 'primary' : 'tertiary';
            const borderColor = isAllowed ? 'border-primary/40' : 'border-error';
            const bgColor = isAllowed ? 'bg-surface-container' : 'bg-error-container/10';
            const resultClass = isAllowed ? 'text-emerald-400' : 'text-error font-bold';

            const entryHtml = `
                <div class="ml-8 border-l-2 border-dashed border-outline-variant/30 h-4"></div>
                <div class="flex items-start gap-4 p-4 ${bgColor} hover:bg-surface-container-high transition-all border-l-2 ${borderColor}">
                    <span class="text-${agentColor} font-bold whitespace-nowrap">[${data.agent}]</span>
                    <div class="space-y-1">
                        <p class="text-on-surface/90">${data.action}: <span class="${resultClass}">${data.result}</span> - ${data.reason}</p>
                        <p class="text-[10px] text-on-surface-variant/60">TIMESTAMP: ${data.timestamp.replace('T', ' ').replace('Z', '')}</p>
                    </div>
                </div>
            `;

            terminalBody.innerHTML += entryHtml;
            terminalBody.scrollTop = terminalBody.scrollHeight;
            
            // Auto-refresh audit trail on new logs
            fetchAudit();
        } catch(e) {
            console.error("[SSE] Failed to parse event data", e);
        }
    };
}

// Initial load
fetchPolicy();
fetchAudit();
setupSSE();
