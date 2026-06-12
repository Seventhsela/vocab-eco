const API_BASE_URL = 'https://vocab-eco-production.up.railway.app';

const wordInput = document.getElementById('wordInput');
const translateButton = document.getElementById('translateButton');
const saveButton = document.getElementById('saveButton');
const saveAsIsButton = document.getElementById('saveAsIsButton');
const historyButton = document.getElementById('historyButton');
const statusNode = document.getElementById('status');
const definitionField = document.getElementById('definitionField');
const synonymsField = document.getElementById('synonymsField');
const historyNode = document.getElementById('history');

function setStatus(message) {
  statusNode.textContent = message;
}

function setLoading(isLoading) {
  translateButton.disabled = isLoading;
  saveButton.disabled = isLoading;
  saveAsIsButton.disabled = isLoading;
  historyButton.disabled = isLoading;
}

async function requestJson(path, options) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: {
      'Content-Type': 'application/json'
    },
    ...options
  });

  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `HTTP ${response.status}`);
  }

  return response.json();
}
function renderHistory(words) {
  if (!Array.isArray(words) || !words.length) {
    historyNode.innerHTML = '<p class="popup__history-empty">Словарь пока пуст.</p>';
    return;
  }

  historyNode.innerHTML = words.map((item) => `
    <article class="popup__history-item">
      <p class="popup__history-word">${item.word || 'Без слова'}</p>
      <p class="popup__history-definition">${item.definition || 'Без определения'}</p>
    </article>
  `).join('');
}

async function translateWord() {
  const text = wordInput.value.trim();
  if (!text) {
    setStatus('Введите слово сначала.');
    return;
  }

  setLoading(true);
  setStatus('Translating...');

  try {
    const data = await requestJson('/translate', {
      method: 'POST',
      body: JSON.stringify({ text })
    });
    definitionField.value = data.definition || '';
    synonymsField.value = data.synonyms || '';
    setStatus('Перевод загружен.');
  } catch (error) {
    setStatus('Не удалось получить перевод.');
    definitionField.value = '';
    synonymsField.value = '';
  } finally {
    setLoading(false);
  }
}

async function saveWord() {
  const word = wordInput.value.trim();
  if (!word) {
    setStatus('Введите слово сначала.');
    return;
  }

  setLoading(true);
  setStatus('Сохраняю...');

  try {
    await requestJson('/words', {
      method: 'POST',
      body: JSON.stringify({
        word,
        definition: definitionField.value,
        synonyms: synonymsField.value
      })
    });
    setStatus('Слово сохранено.');
    await loadHistory();
  } catch (error) {
    setStatus('Не удалось сохранить слово.');
  } finally {
    setLoading(false);
  }
}

async function saveWordAsIs() {
  const word = wordInput.value.trim();
  if (!word) {
    setStatus('Введите слово сначала.');
    return;
  }

  setLoading(true);
  setStatus('Сохраняю как есть...');

  try {
    await requestJson('/add-word', {
      method: 'POST',
      body: JSON.stringify({ word })
    });
    setStatus('Слово сохранено как есть.');
    await loadHistory();
  } catch (error) {
    setStatus('Не удалось сохранить слово как есть.');
  } finally {
    setLoading(false);
  }
}

async function loadHistory() {
  try {
    const data = await requestJson('/words?limit=5', {
      method: 'GET'
    });
    renderHistory(Array.isArray(data.words) ? data.words : []);
  } catch (error) {
    historyNode.innerHTML = `<p class="popup__history-empty">${error.message}</p>`;
  }
}

translateButton.addEventListener('click', translateWord);
saveButton.addEventListener('click', saveWord);
saveAsIsButton.addEventListener('click', saveWordAsIs);
historyButton.addEventListener('click', loadHistory);
wordInput.addEventListener('keydown', (event) => {
  if (event.key === 'Enter') {
    translateWord();
  }
});

loadHistory();
