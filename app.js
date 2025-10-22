const chatEl = document.getElementById('chat');
const formEl = document.getElementById('chat-form');
const messageEl = document.getElementById('message');

const ORIGIN = (typeof location !== 'undefined' && location.origin) ? location.origin : '';
let API_BASE = ORIGIN;
if (!ORIGIN.startsWith('http') || ORIGIN.endsWith(':5500')) {
  API_BASE = 'http://127.0.0.1:5000';
}

/**
 * Append a message bubble to chat.
 */
function addMessage(role, content) {
  const div = document.createElement('div');
  div.className = `msg ${role}`;
  div.textContent = content;
  chatEl.appendChild(div);
  chatEl.scrollTop = chatEl.scrollHeight;
}

const history = [];

formEl.addEventListener('submit', async (e) => {
  e.preventDefault();
  const text = messageEl.value.trim();
  if (!text) return;

  addMessage('user', text);
  history.push({ role: 'user', content: text });
  messageEl.value = '';

  const thinking = '...';
  addMessage('assistant', thinking);
  const thinkingEl = chatEl.lastChild;

  try {
    const res = await fetch(`${API_BASE}/api/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: text, history })
    });

    const raw = await res.text();
    chatEl.removeChild(thinkingEl);

    let data = null;
    try {
      data = raw ? JSON.parse(raw) : null;
    } catch (_) {
      // not JSON
    }

    if (!res.ok) {
      const msg = data && data.error ? data.error : (raw || `HTTP ${res.status}`);
      addMessage('assistant', `Error: ${msg}`);
      return;
    }

    if (!data || data.ok !== true) {
      const msg = data && data.error ? data.error : (raw || 'Unknown error');
      addMessage('assistant', `Error: ${msg}`);
      return;
    }

    addMessage('assistant', data.reply);
    history.push({ role: 'assistant', content: data.reply });
  } catch (err) {
    if (thinkingEl && thinkingEl.parentNode) chatEl.removeChild(thinkingEl);
    addMessage('assistant', `Network error: ${err}`);
  }
});
