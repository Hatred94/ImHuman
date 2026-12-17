/* Живой собеседник — фронтенд логика (Vanilla JS, без CDN) */
const API = 'http://127.0.0.1:8000';
let currentMessageId = null;
let currentTab = 'chat';
let isSending = false;

window.resetAdaptation = resetAdaptation;
window.skipTime = skipTime;
window.sendMessage = sendMessage;
window.sendFeedback = sendFeedback;
window.discussNews = discussNews;
window.selectTab = selectTab;

function showToast(message, type = 'normal', duration = 2500) {
  const container = document.getElementById('toastContainer');
  if (!container) return;
  const toast = document.createElement('div');
  toast.className = 'toast' + (type === 'error' ? ' toast-error' : '');
  toast.textContent = message;
  container.appendChild(toast);
  requestAnimationFrame(() => toast.classList.add('show'));
  setTimeout(() => {
    toast.classList.remove('show');
    setTimeout(() => toast.remove(), 300);
  }, duration);
}

async function loadState() {
  try {
    const res = await fetch(`${API}/api/state`);
    const data = await res.json();
    const moodEl = document.getElementById('moodValue');
    const energyEl = document.getElementById('energyValue');
    const moodBar = document.getElementById('moodBar');
    const energyBar = document.getElementById('energyBar');
    if (moodEl) moodEl.textContent = data.mood.toFixed(2);
    if (energyEl) energyEl.textContent = Math.round(data.energy);
    if (moodBar) moodBar.style.width = Math.max(0, Math.min(100, (data.mood + 1) / 2 * 100)) + '%';
    if (energyBar) energyBar.style.width = data.energy + '%';

    const tw = document.getElementById('topicWeightsList');
    if (tw) {
      tw.innerHTML = '';
      for (const [topic, weight] of Object.entries(data.topic_weights || {})) {
        tw.innerHTML += `
          <div class="topic-item">
            <span class="topic-name">${escapeHtml(topic)}</span>
            <span class="topic-value">${Number(weight).toFixed(2)}</span>
          </div>
          <div class="topic-progress"><div class="fill" style="width:${Math.round(weight * 100)}%"></div></div>
        `;
      }
    }
  } catch (e) {
    showToast('Ошибка загрузки состояния', 'error');
  }
}

async function loadLogs() {
  try {
    const res = await fetch(`${API}/api/logs?limit=30`);
    const logs = await res.json();
    const c = document.getElementById('adaptationLogsList');
    if (!c) return;
    c.innerHTML = '';
    for (const log of logs) {
      const diff = log.new_value != null && log.old_value != null
        ? (parseFloat(log.new_value) > parseFloat(log.old_value) ? '+' : '−')
        : '';
      c.innerHTML += `
        <div class="log-entry">
          <div><span class="log-param">${escapeHtml(log.parameter)}</span> <span class="log-diff">${diff}</span></div>
          <div class="log-reason">${escapeHtml(log.reason)}</div>
        </div>
      `;
    }
  } catch (e) {
    showToast('Ошибка загрузки лога', 'error');
  }
}

async function loadMemories() {
  try {
    const res = await fetch(`${API}/api/memories?limit=50`);
    const memories = await res.json();
    const uf = memories.filter(m => m.type === 'user_fact');
    const le = memories.filter(m => m.type === 'life_event');
    const ufEl = document.getElementById('userFactsList');
    const leEl = document.getElementById('memLifeEventsList');
    const lifeEventsList = document.getElementById('lifeEventsList');
    if (ufEl) {
      ufEl.innerHTML = uf.map(m => `<div class="memory-item">${escapeHtml(m.content)}</div>`).join('')
        || '<div class="memory-item" style="color:#64748b;font-size:0.75rem">Нет фактов</div>';
    }
    if (leEl) {
      leEl.innerHTML = le.map(m => `<div class="memory-item">${escapeHtml(m.content)}</div>`).join('')
        || '<div class="memory-item" style="color:#64748b;font-size:0.75rem">Нет событий</div>';
    }
    if (lifeEventsList) {
      lifeEventsList.innerHTML = le.map(e => `
        <div class="event-item">
          <span class="event-date">${new Date(e.created_at).toLocaleDateString('ru-RU')}</span>
          <span class="event-text">${escapeHtml(e.content)}</span>
        </div>
      `).join('');
    }
  } catch (e) {
    showToast('Ошибка загрузки памяти', 'error');
  }
}

async function loadNews() {
  try {
    const res = await fetch(`${API}/api/news`);
    const news = await res.json();
    const nl = document.getElementById('newsList');
    if (!nl) return;
    nl.innerHTML = news.map(n => `
      <div class="news-item" data-title="${escapeAttr(n.title)}" data-url="${escapeAttr(n.url || '')}">
        <div class="news-title">${escapeHtml(n.title)}</div>
        <div class="news-source">${escapeHtml(n.source)}</div>
      </div>
    `).join('');
    nl.querySelectorAll('.news-item').forEach(el => {
      el.addEventListener('click', () => discussNews(el.dataset.title, el.dataset.url));
    });
  } catch (e) {
    showToast('Ошибка загрузки новостей', 'error');
  }
}

async function loadFriends() {
  const friends = [
    { name: 'Маша', role: 'Бармен, напарница по смене', char: 'Энергичная, знает городские события' },
    { name: 'Дима', role: 'Саксофонист, джазовый клуб', char: 'Меланхоличный, философский' },
    { name: 'Лена', role: 'Бариста, кофейня напротив', char: 'Практичная, любит утренние улочки' }
  ];
  const fl = document.getElementById('friendsList');
  if (!fl) return;
  fl.innerHTML = friends.map(f => `
    <div class="friend-item">
      <div>
        <div class="friend-name">${escapeHtml(f.name)}</div>
        <div class="friend-role">${escapeHtml(f.role)}</div>
        <div class="friend-char">${escapeHtml(f.char)}</div>
      </div>
    </div>
  `).join('');
}

async function loadMessages() {
  try {
    const res = await fetch(`${API}/api/messages`);
    const messages = await res.json();
    const container = document.getElementById('messagesContainer');
    if (!container) return;
    container.innerHTML = '';
    // Если сервер отдаёт новые сверху — разворачиваем; иначе показываем как есть.
    const ordered = Array.isArray(messages) ? [...messages].reverse() : [];
    ordered.forEach(msg => {
      if (msg.role === 'user') {
        addUserMessage(msg.content);
      } else {
        addMessageToDom(msg.content, null, msg.created_at);
      }
    });
  } catch (e) {
    showToast('Ошибка загрузки истории', 'error');
  }
}

async function init() {
  await loadState();
  await loadLogs();
  await loadMemories();
  await loadNews();
  await loadFriends();
  await loadMessages();

  const container = document.getElementById('messagesContainer');
  if (container && !container.innerHTML.trim()) {
    container.innerHTML = `
      <div class="msg-enter fade-in">
        <div class="msg-bubble msg-assistant">
          Здравствуйте! Я Артем, бармен бара «Застава» на Китай-городе. Чем могу вам помочь сегодня?
          <div class="msg-time">Артем • Сейчас</div>
        </div>
      </div>
    `;
  }
  selectTab(currentTab);
}

function selectTab(tabName) {
  // Соответствие вкладок и панелей.
  const panelMap = {
    chat: 'panel-chat',
    persona: 'panel-world',
    inspect: 'panel-inspector'
  };
  currentTab = tabName;

  document.querySelectorAll('.mob-tab').forEach(el => el.classList.remove('active'));
  const btn = document.getElementById('tab-' + tabName);
  if (btn) btn.classList.add('active');

  document.querySelectorAll('.panel-world, .panel-chat, .panel-inspector')
    .forEach(el => el.classList.remove('active'));

  const panelId = panelMap[tabName] || 'panel-chat';
  const panel = document.getElementById(panelId);
  if (panel) panel.classList.add('active');
}

function escapeHtml(text) {
  if (text == null) return '';
  const div = document.createElement('div');
  div.textContent = String(text);
  return div.innerHTML;
}

function escapeAttr(text) {
  if (text == null) return '';
  return String(text)
    .replace(/&/g, '&amp;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

function scrollToBottom() {
  const c = document.getElementById('chatScroll');
  if (c) c.scrollTop = c.scrollHeight;
}

function formatTime(iso) {
  if (!iso) return 'Сейчас';
  try {
    return new Date(iso).toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' });
  } catch {
    return 'Сейчас';
  }
}

function addMessageToDom(text, newsItem, createdAt) {
  const c = document.getElementById('messagesContainer');
  if (!c) return;
  const d = document.createElement('div');
  d.className = 'msg-enter fade-in';
  let nc = '';
  if (newsItem) {
    nc = `
      <div class="news-card">
        <div class="news-label">Источник новости</div>
        <div class="news-title">${escapeHtml(newsItem.title)}</div>
        <a href="${escapeAttr(newsItem.url)}" target="_blank" rel="noopener" class="news-link">Перейти к первоисточнику →</a>
      </div>`;
  }
  d.innerHTML = `
    <div class="msg-bubble msg-assistant">${text}${nc}
      <div class="msg-time">Артем • ${formatTime(createdAt)}</div>
    </div>`;
  c.appendChild(d);
  scrollToBottom();
}

function addUserMessage(text, createdAt) {
  const c = document.getElementById('messagesContainer');
  if (!c) return;
  const d = document.createElement('div');
  d.className = 'msg-enter fade-in';
  d.innerHTML = `
    <div class="msg-bubble msg-user">${escapeHtml(text)}
      <div class="msg-time">Вы • ${formatTime(createdAt)}</div>
    </div>`;
  c.appendChild(d);
  scrollToBottom();
}

async function sendMessage() {
  if (isSending) return;
  const input = document.getElementById('messageInput');
  if (!input) return;
  const text = input.value.trim();
  if (!text) return;

  isSending = true;
  input.value = '';
  currentMessageId = null;
  addUserMessage(text);

  const typing = document.getElementById('typingIndicator');
  const fb = document.getElementById('feedbackButtons');
  if (typing) typing.classList.remove('hidden');
  if (fb) fb.classList.add('hidden');
  scrollToBottom();

  try {
    const res = await fetch(`${API}/api/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: text })
    });
    const data = await res.json();
    if (typing) typing.classList.add('hidden');

    if (data.used_mock) {
      const mt = document.getElementById('modeText');
      const mb = document.getElementById('modeBadge');
      if (mt) mt.textContent = 'MOCK';
      if (mb) mb.className = 'mode-badge';
    }

    addMessageToDom(data.assistant_message, data.news_used, data.created_at);
    currentMessageId = data.message_id || Date.now();
    if (fb) fb.classList.remove('hidden');

    await loadState();
    await loadLogs();
    await loadMemories();
    showToast('Сообщение отправлено');
  } catch (err) {
    if (typing) typing.classList.add('hidden');
    const errBanner = document.getElementById('errorContainer');
    if (errBanner) {
      errBanner.classList.remove('hidden');
      setTimeout(() => errBanner.classList.add('hidden'), 5000);
    }
  } finally {
    isSending = false;
  }
}

async function sendFeedback(feedback) {
  try {
    await fetch(`${API}/api/feedback`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message_id: currentMessageId || 0, feedback })
    });
    const msgs = {
      'shorter': 'Короче поставлено',
      'longer': 'Подробнее поставлено',
      'less_initiative': 'Инициативы меньше',
      'more_initiative': 'Инициатива больше'
    };
    showToast(msgs[feedback] || 'Фидбек сохранен');
    await loadState();
    await loadLogs();
  } catch (e) {
    showToast('Ошибка фидбека', 'error');
  }
}

async function discussNews(title, url) {
  const input = document.getElementById('messageInput');
  if (!input) return;
  input.value = `Что думаешь про эту новость: ${title}`;
  input.focus();
}

async function skipTime() {
  try {
    const res = await fetch(`${API}/api/time/skip`, { method: 'POST' });
    const data = await res.json();

    await loadState();
    await loadLogs();
    await loadMemories();

    const c = document.getElementById('messagesContainer');
    if (!c) return;
    const d = document.createElement('div');
    d.className = 'msg-enter fade-in';
    d.innerHTML = `
      <div class="msg-bubble msg-assistant" style="max-width:100%;text-align:center;background:rgba(20,184,166,0.15);border:1px dashed var(--accent);color:var(--muted);font-size:0.8125rem;padding:0.75rem 1rem;">
        ⏳ Прошёл день. ${escapeHtml(data.new_event?.reason || '')}.
        Энергия: ${Math.round(data.state.energy)}, Настроение: ${data.state.mood.toFixed(2)}.<br>
        ${escapeHtml(data.new_event?.content || '')}
      </div>`;
    c.appendChild(d);
    scrollToBottom();
    showToast('День пройден');
  } catch (e) {
    showToast('Ошибка промотки времени', 'error');
  }
}

async function resetAdaptation() {
  if (!confirm('Сбросить параметры адаптации, память и логи? История чата сохранится.')) return;
  try {
    await fetch(`${API}/api/reset`, { method: 'POST' });
    await loadState();
    await loadLogs();
    await loadMemories();
    showToast('Адаптация сброшена');
  } catch (e) {
    showToast('Ошибка сброса', 'error');
  }
}

document.addEventListener('DOMContentLoaded', () => {
  init();

  const chatForm = document.getElementById('chatForm');
  const resetBtn = document.getElementById('resetBtn');
  const skipBtn = document.getElementById('skipTimeBtn');
  const refreshNewsBtn = document.getElementById('refreshNewsBtn');

  // Единственный обработчик отправки: работает и по клику на кнопку,

  if (chatForm) chatForm.addEventListener('submit', (e) => {
    e.preventDefault();
    sendMessage();
  });

  if (resetBtn) resetBtn.addEventListener('click', resetAdaptation);
  if (skipBtn) skipBtn.addEventListener('click', skipTime);
  if (refreshNewsBtn) refreshNewsBtn.addEventListener('click', loadNews);

  document.getElementById('fbShorter')?.addEventListener('click', () => sendFeedback('shorter'));
  document.getElementById('fbLonger')?.addEventListener('click', () => sendFeedback('longer'));
  document.getElementById('fbLess')?.addEventListener('click', () => sendFeedback('less_initiative'));
  document.getElementById('fbMore')?.addEventListener('click', () => sendFeedback('more_initiative'));

  document.getElementById('tab-chat')?.addEventListener('click', () => selectTab('chat'));
  document.getElementById('tab-persona')?.addEventListener('click', () => selectTab('persona'));
  document.getElementById('tab-inspect')?.addEventListener('click', () => selectTab('inspect'));
});