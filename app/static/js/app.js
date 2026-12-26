const $ = id => document.getElementById(id);
let mode = 'login', currentConversation = null, user = null, activeController = null, isGenerating = false;
let selectedAttachments = [];


const csrfToken = () => document.cookie.split('; ').find(row => row.startsWith('csrf_access_token='))?.split('=').slice(1).join('=');
async function api(path, options = {}) {
  const method = (options.method || 'GET').toUpperCase();
  const headers = { ...(options.headers || {}) };
  if (options.body && !(options.body instanceof FormData)) headers['Content-Type'] = 'application/json';
  const csrf = csrfToken();
  if (csrf && ['POST', 'PATCH', 'PUT', 'DELETE'].includes(method)) headers['X-CSRF-TOKEN'] = decodeURIComponent(csrf);
  const response = await fetch('/api' + path, { credentials: 'same-origin', ...options, method, headers });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.error || 'Request failed.');
  return payload;
}
function showAuth() { $('auth-screen').classList.remove('hidden'); $('app-screen').classList.add('hidden'); }
function showApp() { $('auth-screen').classList.add('hidden'); $('app-screen').classList.remove('hidden'); }
function applyTheme(theme) {
  const dark = theme === 'dark';
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  const button = $('theme-toggle');
  if (button) {
    button.textContent = dark ? '☀ Light mode' : '☾ Dark mode';
    button.setAttribute('aria-label', dark ? 'Switch to light mode' : 'Switch to dark mode');
    button.setAttribute('aria-pressed', String(dark));
  }
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.content = dark ? '#171821' : '#ffffff';
}
const savedTheme = (() => { try { return localStorage.getItem('nexora-theme') || 'light'; } catch (_) { return 'light'; } })();
applyTheme(savedTheme);
$('theme-toggle').onclick = () => {
  const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  applyTheme(next);
  try { localStorage.setItem('nexora-theme', next); } catch (_) { /* Theme still works for this session. */ }
};
function setMode(next) {
  mode = next; $('login-tab').classList.toggle('active', mode === 'login'); $('register-tab').classList.toggle('active', mode === 'register');
  $('name-wrap').classList.toggle('hidden', mode !== 'register'); $('name').required = mode === 'register';
  $('password').autocomplete = mode === 'login' ? 'current-password' : 'new-password'; $('auth-submit').textContent = mode === 'login' ? 'Log in' : 'Create account'; $('auth-error').textContent = '';
}
$('login-tab').onclick = () => setMode('login'); $('register-tab').onclick = () => setMode('register');
$('auth-form').onsubmit = async e => {
  e.preventDefault(); $('auth-error').textContent = ''; $('auth-submit').disabled = true;
  try {
    const data = { email: $('email').value, password: $('password').value };
    if (mode === 'register') data.name = $('name').value;
    const result = await api('/auth/' + (mode === 'login' ? 'login' : 'register'), { method: 'POST', body: JSON.stringify(data) });
    await startApp(result.user);
  } catch (err) { $('auth-error').textContent = err.message; }
  finally { $('auth-submit').disabled = false; }
};
async function startApp(profile) {
  user = profile; $('account-name').textContent = profile.name; $('account-email').textContent = profile.email; showApp();
  await Promise.all([loadConversations(), loadModels()]);
}
$('logout').onclick = async () => {
  if (activeController) activeController.abort();
  try { await api('/auth/logout', { method: 'POST' }); } finally { currentConversation = null; showAuth(); }
};
async function loadModels() {
  try {
    const data = await api('/chat/models'); const select = $('model-select'); select.replaceChildren();
    data.models.forEach(name => { const option = document.createElement('option'); option.value = name; option.textContent = name; select.append(option); });
    select.value = data.default; $('connection-status').textContent = data.connected ? '● Ollama connected' : '● Ollama not detected';
    $('connection-status').classList.toggle('offline', !data.connected);
  } catch (_) { $('connection-status').textContent = '● Model status unavailable'; $('connection-status').classList.add('offline'); }
}
async function loadConversations() {
  const data = await api('/conversations'); const nav = $('conversation-list'); nav.replaceChildren();
  data.conversations.forEach(c => {
    const item = document.createElement('div'); item.className = 'conversation-item';
    const b = document.createElement('button'); b.type = 'button'; b.className = 'conversation' + (c.id === currentConversation ? ' selected' : '');
    b.textContent = c.title; b.title = c.title; b.onclick = () => openConversation(c.id);
    const menu = document.createElement('div'); menu.className = 'conversation-menu';
    const trigger = document.createElement('button'); trigger.type = 'button'; trigger.className = 'conversation-menu-trigger'; trigger.textContent = '⋯'; trigger.title = 'Chat options'; trigger.setAttribute('aria-label', `Options for ${c.title}`);
    trigger.onclick = e => { e.stopPropagation(); const wasOpen = menu.classList.contains('open'); nav.querySelectorAll('.conversation-menu.open').forEach(el => el.classList.remove('open')); menu.classList.toggle('open', !wasOpen); };
    const rename = document.createElement('button'); rename.type = 'button'; rename.textContent = 'Rename';
    rename.onclick = async e => { e.stopPropagation(); menu.classList.remove('open'); const title = prompt('Rename chat:', c.title); if (title?.trim()) { try { await api('/conversations/' + c.id, { method: 'PATCH', body: JSON.stringify({ title: title.trim() }) }); await loadConversations(); } catch (err) { alert(err.message); } } };
    const del = document.createElement('button'); del.type = 'button'; del.className = 'delete-chat-action'; del.textContent = 'Delete';
    del.onclick = async e => {
      e.stopPropagation(); menu.classList.remove('open');
      if (!confirm(`Delete “${c.title}”? This will permanently delete its messages.`)) return;
      try {
        if (currentConversation === c.id && activeController) activeController.abort();
        await api('/conversations/' + c.id, { method: 'DELETE' });
        if (currentConversation === c.id) { currentConversation = null; showWelcome(); $('message-input').value = ''; }
        await loadConversations(); $('message-input').focus();
      } catch (err) { alert(err.message); }
    };
    menu.append(rename, del); item.append(b, trigger, menu); nav.append(item);
  });
  document.addEventListener('click', closeConversationMenus, { once: true });
}
function closeConversationMenus() { document.querySelectorAll('.conversation-menu.open').forEach(el => el.classList.remove('open')); }

function showWelcome() {
  const box = $('chat-content'); box.replaceChildren();
  const welcome = document.createElement('div'); welcome.className = 'welcome';
  welcome.innerHTML = '<div class="welcome-icon">✦</div><h1>What can I help with?</h1><p>Your AI workspace starts here.</p><div class="suggestions"><button data-prompt="Explain a complex topic in simple terms." type="button">Explain a topic</button><button data-prompt="Help me brainstorm creative ideas." type="button">Brainstorm ideas</button><button data-prompt="Help me write a professional email." type="button">Write something</button></div>';
  welcome.querySelectorAll('[data-prompt]').forEach(b => b.onclick = () => { $('message-input').value = b.dataset.prompt; $('message-input').focus(); }); box.append(welcome);
}
function escapeHTML(value) { return value.replace(/[&<>"']/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch])); }
function markdown(value) {
  // Escape first, then apply a deliberately small, safe Markdown subset.
  let safe = escapeHTML(value);
  const code = [];
  safe = safe.replace(/```([\w+-]*)\n?([\s\S]*?)```/g, (_, lang, body) => {
    const token = `@@CODE${code.length}@@`; code.push(`<pre><code${lang ? ` class="language-${lang}"` : ''}>${body.replace(/^\n|\n$/g, '')}</code></pre>`); return token;
  });
  safe = safe.replace(/`([^`\n]+)`/g, '<code>$1</code>')
    .replace(/^### (.*)$/gm, '<h3>$1</h3>').replace(/^## (.*)$/gm, '<h2>$1</h2>').replace(/^# (.*)$/gm, '<h1>$1</h1>')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>').replace(/\*(.+?)\*/g, '<em>$1</em>')
    .replace(/^\s*[-*] (.*)$/gm, '<li>$1</li>').replace(/(?:<li>.*?<\/li>\n?)+/gs, m => `<ul>${m}</ul>`)
    .replace(/\n/g, '<br>');
  code.forEach((block, i) => { safe = safe.replace(`@@CODE${i}@@`, block); });
  return safe;
}
function appendMessage(role, content, options = {}) {
  const wrap = document.createElement('article'); wrap.className = 'message ' + role; if (options.id) wrap.dataset.messageId = options.id;
  const label = document.createElement('b'); label.textContent = role === 'user' ? 'You' : 'Nexora';
  const text = document.createElement('div'); text.className = 'message-body'; text.innerHTML = role === 'assistant' ? markdown(content) : escapeHTML(content).replace(/\n/g, '<br>');
  wrap.append(label, text);
  if (options.attachments?.length) addAttachmentReferences(wrap, options.attachments);
  if (role === 'assistant' && options.sources?.length) addSourceReferences(wrap, options.sources);
  if (role === 'assistant' && options.actions !== false) addMessageActions(wrap, content);
  $('chat-content').append(wrap); $('chat-content').scrollTop = $('chat-content').scrollHeight; return { wrap, text };
}
function addAttachmentReferences(wrap, attachments) {
  const row = document.createElement('div'); row.className = 'message-attachments';
  attachments.forEach(file => {
    const chip = document.createElement('span'); chip.className = 'message-attachment';
    chip.textContent = '📎 ' + file.filename; chip.title = file.filename; row.append(chip);
  });
  wrap.append(row);
}
function addSourceReferences(wrap, sources) {
  const row = document.createElement('div'); row.className = 'source-references';
  const heading = document.createElement('strong'); heading.textContent = 'Sources'; row.append(heading);
  sources.forEach((source, index) => {
    const item = document.createElement('span');
    item.textContent = `[${index + 1}] ${source.filename}${source.page_number ? ` · page/slide ${source.page_number}` : ''}`;
    row.append(item);
  });
  wrap.append(row);
}
function addMessageActions(wrap, content) {
  const actions = document.createElement('div'); actions.className = 'message-actions';
  const copy = document.createElement('button'); copy.type = 'button'; copy.textContent = 'Copy';
  copy.onclick = async () => { try { await navigator.clipboard.writeText(content); copy.textContent = 'Copied'; setTimeout(() => copy.textContent = 'Copy', 1200); } catch (_) { copy.textContent = 'Copy unavailable'; } };
  const regen = document.createElement('button'); regen.type = 'button'; regen.textContent = 'Regenerate'; regen.onclick = regenerateResponse;
  actions.append(copy, regen); wrap.append(actions);
}
function renderMessages(messages) {
  const box = $('chat-content'); box.replaceChildren(); if (!messages.length) { showWelcome(); return; }
  messages.forEach(m => appendMessage(m.role, m.content, { id: m.id, actions: false, sources: m.sources || [], attachments: m.attachments || [] }));
  const latestAssistant = messages.at(-1)?.role === 'assistant' ? [...box.querySelectorAll('.message.assistant')].at(-1) : null;
  if (latestAssistant) addMessageActions(latestAssistant, messages.at(-1).content);
  box.scrollTop = box.scrollHeight;
}
async function openConversation(id) {
  try { const data = await api('/conversations/' + id); currentConversation = id; clearStagedAttachments(); renderMessages(data.conversation.messages); await loadConversations(); }
  catch (err) { alert(err.message); }
}
async function newConversation() {
  // Reuse the already-open empty chat instead of creating duplicate empty records.
  const hasMessages = Boolean($('chat-content').querySelector('.message'));
  if (currentConversation && !hasMessages) {
    showWelcome(); $('message-input').focus(); return;
  }
  const data = await api('/conversations', { method: 'POST', body: JSON.stringify({}) });
  currentConversation = data.conversation.id; clearStagedAttachments(); showWelcome(); await loadConversations(); $('message-input').focus();
}
$('new-chat').onclick = () => newConversation().catch(err => alert(err.message)); $('mobile-new').onclick = $('new-chat').onclick;
function setGenerating(active) {
  // The composer remains editable, but sending is blocked until generation settles.
  $('send-button').classList.toggle('hidden', active);
  $('send-button').disabled = active;
  $('stop-button').classList.toggle('hidden', !active);
  $('message-input').disabled = false;
  $('attach-button').disabled = active;
  $('attachment-input').disabled = active;
  $('model-select').disabled = active;
  $('message-form').classList.toggle('is-generating', active);
}
$('stop-button').onclick = () => { if (activeController) activeController.abort(); };
async function consumeStream(url, body, target, signal) {
  const headers = { 'Content-Type': 'application/json' }; const csrf = csrfToken();
  if (csrf) headers['X-CSRF-TOKEN'] = decodeURIComponent(csrf);
  const response = await fetch('/api' + url, { method: 'POST', credentials: 'same-origin', headers, body: JSON.stringify(body), signal });
  if (!response.ok) { const payload = await response.json().catch(() => ({})); throw new Error(payload.error || 'Could not start model generation.'); }
  if (!response.body) throw new Error('Streaming is not supported by this browser.');
  const reader = response.body.getReader(), decoder = new TextDecoder(); let buffer = '', answer = '', completed = false;
  while (true) {
    const { value, done } = await reader.read(); if (done) break;
    buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n');
    const events = buffer.split('\n\n'); buffer = events.pop();
    for (const eventText of events) {
      const eventName = eventText.match(/^event: (.+)$/m)?.[1]; const dataLine = eventText.split('\n').find(line => line.startsWith('data: '));
      if (!dataLine) continue; const payload = JSON.parse(dataLine.slice(6));
      if (eventName === 'token') { answer += payload.content; target.innerHTML = markdown(answer); $('chat-content').scrollTop = $('chat-content').scrollHeight; }
      if (eventName === 'error') throw new Error(payload.error || 'Generation failed.');
      if (eventName === 'done') { completed = true; target.closest('.message').dataset.messageId = payload.message.id; target.closest('.message').dataset.sources = JSON.stringify(payload.sources || payload.message.sources || []); }
    }
  }
  if (!completed) throw new Error('Generation stopped before the response was saved.');
  return answer;
}
async function sendMessage(content, attachmentsToSend = selectedAttachments.slice()) {
  if (isGenerating) return;
  if (!content.trim() && !attachmentsToSend.length) return;
  if (!content.trim() && attachmentsToSend.length) content = 'Please review the attached file(s).';
  isGenerating = true;
  setGenerating(true);
  let pending = null;
  let conversationId = null;
  let succeeded = false;
  try {
    if (!currentConversation) await newConversation();
    conversationId = currentConversation;
    appendMessage('user', content, { attachments: attachmentsToSend });
    pending = appendMessage('assistant', '', { actions: false });
    pending.wrap.classList.add('generating');
    activeController = new AbortController();
    const answer = await consumeStream(`/chat/${conversationId}/stream`, { content, model: $('model-select').value, attachment_ids: attachmentsToSend.map(file => file.id) }, pending.text, activeController.signal);
    pending.wrap.classList.remove('generating');
    pending.wrap.remove();
    appendMessage('assistant', answer, { id: pending.wrap.dataset.messageId, sources: JSON.parse(pending.wrap.dataset.sources || '[]') });
    succeeded = true;
    if (attachmentsToSend.length) { selectedAttachments = selectedAttachments.filter(file => !attachmentsToSend.some(sent => sent.id === file.id)); renderStagedAttachments(); }
  } catch (err) {
    if (pending) {
      pending.wrap.classList.remove('generating');
      if (err.name === 'AbortError') pending.text.textContent = 'Generation stopped. Your message is saved; send another message to continue.';
      else { pending.text.textContent = `Unable to generate a response: ${err.message}`; pending.wrap.classList.add('error-message'); }
      const actions = document.createElement('div'); actions.className = 'message-actions';
      const retry = document.createElement('button'); retry.type = 'button'; retry.textContent = 'Retry'; retry.onclick = () => sendMessage(content);
      actions.append(retry); pending.wrap.append(actions);
    } else {
      alert(err.message || 'Could not start the conversation.');
    }
  } finally {
    activeController = null;
    isGenerating = false;
    setGenerating(false);
    $('message-input').disabled = false;
    $('send-button').disabled = false;
    $('model-select').disabled = false;
    $('message-input').focus();
  }
  // The server assigns the title only after a successful first assistant response.
  if (succeeded && conversationId) {
    try { await loadConversations(); }
    catch (err) { console.error('Could not refresh conversations:', err); }
  }
}
$('message-form').onsubmit = async e => {
  e.preventDefault(); const content = $('message-input').value.trim(); if ((!content && !selectedAttachments.length) || isGenerating || activeController) return;
  $('message-input').value = ''; $('message-input').style.height = 'auto'; await sendMessage(content, selectedAttachments.slice());
};
$('message-input').addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); $('message-form').requestSubmit(); } });
$('message-input').addEventListener('input', () => { $('message-input').style.height = 'auto'; $('message-input').style.height = Math.min($('message-input').scrollHeight, 180) + 'px'; });
function renderStagedAttachments() {
  const tray = $('attachment-list'); tray.replaceChildren();
  selectedAttachments.forEach(file => {
    const chip = document.createElement('span'); chip.className = 'composer-attachment';
    const name = document.createElement('span'); name.textContent = file.filename; name.title = file.filename;
    const remove = document.createElement('button'); remove.type = 'button'; remove.textContent = '×'; remove.setAttribute('aria-label', `Remove ${file.filename}`);
    remove.onclick = async () => {
      if (isGenerating) return;
      try { await api(`/chat/${currentConversation}/attachments/${file.id}`, { method: 'DELETE' }); selectedAttachments = selectedAttachments.filter(item => item.id !== file.id); renderStagedAttachments(); }
      catch (err) { alert(err.message); }
    };
    chip.append(name, remove); tray.append(chip);
  });
  tray.classList.toggle('has-files', selectedAttachments.length > 0);
}
function clearStagedAttachments() { selectedAttachments = []; renderStagedAttachments(); $('attachment-input').value = ''; }
$('attach-button').onclick = () => { if (!isGenerating) $('attachment-input').click(); };
$('attachment-input').onchange = async () => {
  const files = Array.from($('attachment-input').files || []); $('attachment-input').value = '';
  if (!files.length) return;
  if (isGenerating) { alert('Wait until Nexora finishes responding before attaching files for the next message.'); return; }
  try {
    if (!currentConversation) await newConversation();
    const maxFiles = 5 - selectedAttachments.length;
    if (files.length > maxFiles) throw new Error('You can attach up to 5 files to one message.');
    const form = new FormData(); files.forEach(file => form.append('files', file));
    $('attach-button').disabled = true; $('attach-button').textContent = '…';
    const result = await api(`/chat/${currentConversation}/attachments`, { method: 'POST', body: form });
    selectedAttachments.push(...result.attachments); renderStagedAttachments();
  } catch (err) { alert(err.message); }
  finally { $('attach-button').disabled = false; $('attach-button').textContent = '＋'; }
};

async function regenerateResponse() {
  if (!currentConversation || isGenerating || activeController) return;
  isGenerating = true;
  const last = $('chat-content').querySelector('.message.assistant:last-of-type'); if (last) last.remove();
  const pending = appendMessage('assistant', '', { actions: false }); pending.wrap.classList.add('generating'); activeController = new AbortController(); setGenerating(true);
  try {
    const answer = await consumeStream(`/chat/${currentConversation}/regenerate`, { model: $('model-select').value }, pending.text, activeController.signal);
    pending.wrap.remove(); appendMessage('assistant', answer, { id: pending.wrap.dataset.messageId, sources: JSON.parse(pending.wrap.dataset.sources || '[]') });
  } catch (err) { pending.text.textContent = err.name === 'AbortError' ? 'Regeneration stopped.' : `Unable to regenerate: ${err.message}`; pending.wrap.classList.add('error-message'); }
  finally { activeController = null; isGenerating = false; setGenerating(false); $('message-input').disabled = false; $('send-button').disabled = false; $('model-select').disabled = false; $('message-input').focus(); }
}

// Phase 3: user-controlled memory and personalization.
const personalizationModal = $('personalization-modal');
$('personalization-open').onclick = async () => { personalizationModal.classList.remove('hidden'); $('settings-status').textContent = ''; await loadPersonalization(); };
$('personalization-close').onclick = () => personalizationModal.classList.add('hidden');
personalizationModal.addEventListener('click', e => { if (e.target === personalizationModal) personalizationModal.classList.add('hidden'); });
async function loadPersonalization() {
  try {
    const [settings, memories] = await Promise.all([api('/personalization'), api('/personalization/memories')]);
    $('memory-enabled').checked = settings.settings.memory_enabled;
    $('response-style').value = settings.settings.response_style;
    $('preferred-language').value = settings.settings.preferred_language;
    $('custom-instructions').value = settings.settings.custom_instructions;
    renderMemories(memories.memories);
  } catch (err) { $('settings-status').textContent = err.message; }
}
$('personalization-form').onsubmit = async e => {
  e.preventDefault(); $('settings-status').textContent = 'Saving…';
  try {
    await api('/personalization', { method: 'PUT', body: JSON.stringify({
      memory_enabled: $('memory-enabled').checked, response_style: $('response-style').value,
      preferred_language: $('preferred-language').value.trim() || 'Auto', custom_instructions: $('custom-instructions').value
    }) });
    $('settings-status').textContent = 'Preferences saved.';
  } catch (err) { $('settings-status').textContent = err.message; }
};
function renderMemories(items) {
  const list = $('memory-list'); list.replaceChildren();
  if (!items.length) { const empty = document.createElement('p'); empty.className = 'memory-empty'; empty.textContent = 'No saved memories yet. You can add one above or let Nexora learn useful details from your chats.'; list.append(empty); return; }
  items.forEach(memory => {
    const row = document.createElement('div'); row.className = 'memory-item';
    const body = document.createElement('div'); const content = document.createElement('span'); content.textContent = memory.content;
    const meta = document.createElement('small'); meta.textContent = `${memory.category} · ${memory.source === 'automatic' ? 'Saved from chat' : 'Added by you'}`;
    body.append(content, meta); const remove = document.createElement('button'); remove.type = 'button'; remove.textContent = 'Delete'; remove.setAttribute('aria-label', 'Delete memory');
    remove.onclick = async () => { try { await api('/personalization/memories/' + memory.id, { method: 'DELETE' }); await loadPersonalization(); } catch (err) { alert(err.message); } };
    row.append(body, remove); list.append(row);
  });
}
$('add-memory-form').onsubmit = async e => {
  e.preventDefault(); const content = $('new-memory').value.trim(); if (!content) return;
  try { await api('/personalization/memories', { method: 'POST', body: JSON.stringify({ content, category: 'general' }) }); $('new-memory').value = ''; await loadPersonalization(); }
  catch (err) { alert(err.message); }
};

// Phase 4: personal document library and retrieval-augmented answers.
const knowledgeModal = $('knowledge-modal');
$('knowledge-open').onclick = async () => { knowledgeModal.classList.remove('hidden'); $('document-status').textContent = ''; await loadDocuments(); };
$('knowledge-close').onclick = () => knowledgeModal.classList.add('hidden');
knowledgeModal.addEventListener('click', e => { if (e.target === knowledgeModal) knowledgeModal.classList.add('hidden'); });
async function loadDocuments() {
  try {
    const data = await api('/documents'); const list = $('document-list'); list.replaceChildren();
    if (!data.documents.length) { const empty = document.createElement('p'); empty.className = 'memory-empty'; empty.textContent = 'No documents yet. Upload a file to create your private knowledge base.'; list.append(empty); return; }
    data.documents.forEach(doc => {
      const row = document.createElement('div'); row.className = 'document-item';
      const details = document.createElement('div'); const name = document.createElement('b'); name.textContent = doc.filename;
      const meta = document.createElement('small'); meta.textContent = `${doc.file_type.toUpperCase()} · ${formatBytes(doc.size_bytes)} · ${doc.chunk_count} searchable sections`;
      details.append(name, meta); const remove = document.createElement('button'); remove.type = 'button'; remove.textContent = 'Delete';
      remove.onclick = async () => { if (!confirm(`Delete ${doc.filename} and its indexed content?`)) return; try { await api('/documents/' + doc.id, { method: 'DELETE' }); await loadDocuments(); } catch (err) { alert(err.message); } };
      row.append(details, remove); list.append(row);
    });
  } catch (err) { $('document-status').textContent = err.message; }
}
function formatBytes(bytes) { if (bytes < 1024) return `${bytes} B`; if (bytes < 1048576) return `${(bytes / 1024).toFixed(1)} KB`; return `${(bytes / 1048576).toFixed(1)} MB`; }
$('document-upload-form').onsubmit = async e => {
  e.preventDefault(); const file = $('document-file').files[0]; if (!file) return;
  const button = $('document-upload-button'); button.disabled = true; $('document-status').textContent = 'Uploading and indexing…';
  try {
    const form = new FormData(); form.append('file', file);
    await api('/documents', { method: 'POST', body: form });
    $('document-file').value = ''; $('document-status').textContent = 'Document indexed successfully.'; await loadDocuments();
  } catch (err) { $('document-status').textContent = err.message; }
  finally { button.disabled = false; }
};

(async () => { try { const data = await api('/auth/me'); await startApp(data.user); } catch (_) { showAuth(); } })();
