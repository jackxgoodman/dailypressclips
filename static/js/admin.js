/* ════════════════════════════════════════════════════════════════
   Admin page JavaScript
   ════════════════════════════════════════════════════════════════ */

/* ── Shared helpers ───────────────────────────────────────────── */

function showFeedback(el, msg, type) {
  el.textContent = msg;
  el.className = 'form-feedback ' + type;
  if (type === 'success') {
    setTimeout(() => { el.textContent = ''; el.className = 'form-feedback'; }, 4000);
  }
}

async function apiFetch(url, method, body) {
  const res = await fetch(url, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  return { ok: res.ok, status: res.status, data };
}

/* ── Tag / keyword input ──────────────────────────────────────── */

function makeTagManager(inputId, tagListId) {
  const input = document.getElementById(inputId);
  const tagList = document.getElementById(tagListId);
  const tags = [];

  function addTag(val) {
    val = val.trim().replace(/,+$/, '').trim();
    if (!val || tags.includes(val)) return;
    tags.push(val);
    render();
  }

  function removeTag(val) {
    const i = tags.indexOf(val);
    if (i > -1) { tags.splice(i, 1); render(); }
  }

  function render() {
    tagList.innerHTML = '';
    tags.forEach(t => {
      const pill = document.createElement('span');
      pill.className = 'tag-pill';
      pill.innerHTML = `${escHtml(t)}<button type="button" aria-label="Remove ${escHtml(t)}">&times;</button>`;
      pill.querySelector('button').addEventListener('click', () => removeTag(t));
      tagList.appendChild(pill);
    });
    // Keep input accessible
    tagList.parentElement.addEventListener('click', () => input.focus());
  }

  input.addEventListener('keydown', e => {
    if (e.key === 'Enter' || e.key === ',') {
      e.preventDefault();
      addTag(input.value);
      input.value = '';
    } else if (e.key === 'Backspace' && !input.value && tags.length) {
      removeTag(tags[tags.length - 1]);
    }
  });
  input.addEventListener('blur', () => {
    if (input.value) { addTag(input.value); input.value = ''; }
  });

  return { getTags: () => [...tags], setTags: (list) => { tags.length = 0; list.forEach(t => tags.push(t)); render(); }, clear: () => { tags.length = 0; render(); } };
}

function escHtml(str) {
  return str.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

/* ── Create bucket ─────────────────────────────────────────────── */

const createTags = makeTagManager('keyword-input', 'keyword-tags');
const createForm = document.getElementById('create-bucket-form');
const bucketFeedback = document.getElementById('bucket-feedback');

createForm.addEventListener('submit', async e => {
  e.preventDefault();
  const name = document.getElementById('bucket-name').value.trim();
  const description = document.getElementById('bucket-desc').value.trim();
  const keywords = createTags.getTags();

  const btn = createForm.querySelector('[type=submit]');
  btn.disabled = true;
  btn.textContent = 'Creating…';

  const { ok, data } = await apiFetch('/admin/api/buckets', 'POST', { name, description, keywords });

  btn.disabled = false;
  btn.textContent = 'Create Bucket';

  if (ok) {
    showFeedback(bucketFeedback, 'Bucket created. Reload to see it in all lists.', 'success');
    createForm.reset();
    createTags.clear();
    addBucketToMgmtList(data.id, name, keywords, description);
    addBucketToSelects(data.id, name);
  } else {
    showFeedback(bucketFeedback, data.error || 'Something went wrong.', 'error');
  }
});

function addBucketToMgmtList(id, name, keywords, description) {
  const list = document.getElementById('bucket-mgmt-list');
  if (!list) return;

  // Remove empty-state text if present
  const empty = list.querySelector('.panel-empty');
  if (empty) empty.remove();

  const li = document.createElement('li');
  li.className = 'bucket-mgmt-item';
  li.id = 'bmgmt-' + id;
  li.dataset.bucketId = id;
  li.innerHTML = `
    <div class="bucket-mgmt-info">
      <span class="bucket-mgmt-name">${escHtml(name)}</span>
      ${keywords.length ? `<span class="bucket-mgmt-keywords">${keywords.map(escHtml).join(', ')}</span>` : ''}
      <span class="bucket-mgmt-count">0 stories</span>
    </div>
    <div class="bucket-mgmt-actions">
      <button class="btn-icon btn-icon--edit" title="Edit bucket"
        onclick="editBucket(${id}, ${JSON.stringify(name)}, ${JSON.stringify(description)}, ${JSON.stringify(keywords)})"
        aria-label="Edit ${escHtml(name)}">
        <svg width="14" height="14" viewBox="0 0 14 14" fill="none"><path d="M9.5 2.5l2 2L4 12H2v-2L9.5 2.5z" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/></svg>
      </button>
      <button class="btn-icon btn-icon--delete" title="Delete bucket"
        onclick="deleteBucket(${id}, ${JSON.stringify(name)})"
        aria-label="Delete ${escHtml(name)}">
        <svg width="14" height="14" viewBox="0 0 14 14" fill="none"><path d="M2 4h10M5 4V2.5h4V4M5.5 6.5v4M8.5 6.5v4M3 4l.8 7.2a1 1 0 001 .8h4.4a1 1 0 001-.8L11 4" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/></svg>
      </button>
    </div>`;
  list.appendChild(li);
}

function addBucketToSelects(id, name) {
  ['story-bucket', 'filter-bucket'].forEach(selectId => {
    const sel = document.getElementById(selectId);
    if (!sel) return;
    const opt = document.createElement('option');
    opt.value = id;
    opt.textContent = name;
    sel.appendChild(opt);
  });
}

/* ── Delete bucket ─────────────────────────────────────────────── */

async function deleteBucket(id, name) {
  if (!confirm(`Delete bucket "${name}" and all its stories? This cannot be undone.`)) return;
  const { ok } = await apiFetch(`/admin/api/buckets/${id}`, 'DELETE');
  if (ok) {
    document.getElementById('bmgmt-' + id)?.remove();
    // Remove from selects
    document.querySelectorAll(`option[value="${id}"]`).forEach(o => o.remove());
    // Remove stories in list
    document.querySelectorAll(`.admin-story[data-bucket-id="${id}"]`).forEach(el => el.remove());
    showFeedback(bucketFeedback, `"${name}" deleted.`, 'success');
  } else {
    alert('Failed to delete bucket.');
  }
}

/* ── Edit bucket modal ─────────────────────────────────────────── */

const editModal = document.getElementById('edit-modal');
const editForm = document.getElementById('edit-bucket-form');
const editFeedback = document.getElementById('edit-feedback');
const editTags = makeTagManager('edit-keyword-input', 'edit-keyword-tags');

function editBucket(id, name, description, keywords) {
  document.getElementById('edit-bucket-id').value = id;
  document.getElementById('edit-bucket-name').value = name;
  document.getElementById('edit-bucket-desc').value = description || '';
  editTags.setTags(keywords || []);
  editModal.hidden = false;
  document.getElementById('edit-bucket-name').focus();
}

function closeEditModal() {
  editModal.hidden = true;
  editFeedback.textContent = '';
}

editModal.addEventListener('click', e => {
  if (e.target === editModal) closeEditModal();
});

document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && !editModal.hidden) closeEditModal();
});

editForm.addEventListener('submit', async e => {
  e.preventDefault();
  const id = document.getElementById('edit-bucket-id').value;
  const name = document.getElementById('edit-bucket-name').value.trim();
  const description = document.getElementById('edit-bucket-desc').value.trim();
  const keywords = editTags.getTags();

  const btn = editForm.querySelector('[type=submit]');
  btn.disabled = true;
  btn.textContent = 'Saving…';

  const { ok, data } = await apiFetch(`/admin/api/buckets/${id}`, 'PUT', { name, description, keywords });

  btn.disabled = false;
  btn.textContent = 'Save Changes';

  if (ok) {
    // Update mgmt list item
    const item = document.getElementById('bmgmt-' + id);
    if (item) {
      item.querySelector('.bucket-mgmt-name').textContent = name;
      const kwEl = item.querySelector('.bucket-mgmt-keywords');
      if (kwEl) kwEl.textContent = keywords.join(', ');
    }
    // Update selects
    document.querySelectorAll(`option[value="${id}"]`).forEach(o => { o.textContent = name; });
    closeEditModal();
  } else {
    showFeedback(editFeedback, data.error || 'Failed to save.', 'error');
  }
});

/* ── Link rows (add story form) ────────────────────────────────── */

const linksContainer = document.getElementById('links-container');
let linkCount = 0;

function addLinkRow(titleVal, urlVal, sourceVal) {
  if (linkCount >= 4) return;
  linkCount++;
  const row = document.createElement('div');
  row.className = 'link-row';
  row.dataset.linkIdx = linkCount;
  row.innerHTML = `
    <input class="field-input" type="text" placeholder="Article title" name="link_title_${linkCount}" value="${escHtml(titleVal||'')}" required>
    <input class="field-input" type="url"  placeholder="https://…"     name="link_url_${linkCount}"   value="${escHtml(urlVal||'')}" required>
    <input class="field-input" type="text" placeholder="Source name"   name="link_source_${linkCount}" value="${escHtml(sourceVal||'')}">
    <button type="button" class="link-row-remove" aria-label="Remove link">&times;</button>`;
  row.querySelector('.link-row-remove').addEventListener('click', () => {
    row.remove();
    linkCount = Math.max(0, linkCount - 1);
    updateAddLinkBtn();
  });
  linksContainer.appendChild(row);
  updateAddLinkBtn();
}

function updateAddLinkBtn() {
  const btn = document.getElementById('add-link-btn');
  if (btn) btn.style.display = linkCount >= 4 ? 'none' : '';
}

document.getElementById('add-link-btn').addEventListener('click', () => addLinkRow());

// Start with 2 link rows
addLinkRow();
addLinkRow();

/* ── Create story ──────────────────────────────────────────────── */

const storyForm = document.getElementById('create-story-form');
const storyFeedback = document.getElementById('story-feedback');

storyForm.addEventListener('submit', async e => {
  e.preventDefault();
  const bucket_id = Number(document.getElementById('story-bucket').value);
  const summary = document.getElementById('story-summary').value.trim();

  const rows = linksContainer.querySelectorAll('.link-row');
  const links = [];
  rows.forEach(row => {
    const title  = row.querySelector('[name^="link_title_"]')?.value.trim() || '';
    const url    = row.querySelector('[name^="link_url_"]')?.value.trim()   || '';
    const source = row.querySelector('[name^="link_source_"]')?.value.trim() || '';
    if (title && url) links.push({ title, url, source });
  });

  if (!bucket_id) { showFeedback(storyFeedback, 'Please select a bucket.', 'error'); return; }
  if (!summary)   { showFeedback(storyFeedback, 'Summary is required.', 'error'); return; }
  if (links.length < 2) { showFeedback(storyFeedback, 'At least 2 links are required.', 'error'); return; }

  const btn = storyForm.querySelector('[type=submit]');
  btn.disabled = true;
  btn.textContent = 'Adding…';

  const { ok, data } = await apiFetch('/admin/api/stories', 'POST', { bucket_id, summary, links });

  btn.disabled = false;
  btn.textContent = 'Add Story';

  if (ok) {
    showFeedback(storyFeedback, 'Story added.', 'success');
    storyForm.reset();
    linksContainer.innerHTML = '';
    linkCount = 0;
    addLinkRow();
    addLinkRow();
    addStoryToList(data.id, bucket_id, summary, links);
    updateBucketCount(bucket_id, 1);
  } else {
    showFeedback(storyFeedback, data.error || 'Failed to add story.', 'error');
  }
});

function addStoryToList(id, bucketId, summary, links) {
  const list = document.getElementById('stories-list');
  if (!list) return;
  const emptyMsg = list.querySelector('.panel-empty');
  if (emptyMsg) emptyMsg.remove();

  const bucketOpt = document.querySelector(`#story-bucket option[value="${bucketId}"]`);
  const bucketName = bucketOpt ? bucketOpt.textContent : '';

  const div = document.createElement('div');
  div.className = 'admin-story';
  div.dataset.bucketId = bucketId;
  div.dataset.storyId = id;
  div.innerHTML = `
    <div class="admin-story-meta">
      <span class="admin-story-bucket">${escHtml(bucketName)}</span>
    </div>
    <p class="admin-story-summary">${escHtml(summary)}</p>
    <ul class="admin-story-links">
      ${links.map(l => `<li>${l.source ? `<span class="link-source">${escHtml(l.source)}</span>` : ''}<a href="${escHtml(l.url)}" target="_blank" rel="noopener noreferrer">${escHtml(l.title)}</a></li>`).join('')}
    </ul>
    <button class="btn btn--danger btn--sm" onclick="deleteStory(${id})">Delete</button>`;
  list.prepend(div);
}

/* ── Delete story ──────────────────────────────────────────────── */

async function deleteStory(id) {
  if (!confirm('Delete this story?')) return;
  const { ok } = await apiFetch(`/admin/api/stories/${id}`, 'DELETE');
  if (ok) {
    const el = document.querySelector(`.admin-story[data-story-id="${id}"]`);
    if (el) {
      updateBucketCount(Number(el.dataset.bucketId), -1);
      el.remove();
    }
  } else {
    alert('Failed to delete story.');
  }
}

/* ── Filter stories by bucket ──────────────────────────────────── */

document.getElementById('filter-bucket')?.addEventListener('change', function () {
  const val = this.value;
  document.querySelectorAll('.admin-story').forEach(el => {
    el.style.display = (!val || el.dataset.bucketId === val) ? '' : 'none';
  });
});

/* ── Helpers ───────────────────────────────────────────────────── */

function updateBucketCount(bucketId, delta) {
  const item = document.getElementById('bmgmt-' + bucketId);
  if (!item) return;
  const countEl = item.querySelector('.bucket-mgmt-count');
  if (!countEl) return;
  const current = parseInt(countEl.textContent) || 0;
  const next = Math.max(0, current + delta);
  countEl.textContent = next + (next === 1 ? ' story' : ' stories');
}
