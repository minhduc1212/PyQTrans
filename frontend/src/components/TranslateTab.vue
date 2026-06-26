<script setup>
import { ref, reactive, watch, onMounted, onUnmounted } from 'vue';
import api from '../services/api';

const props = defineProps({
  settings: {
    type: Object,
    required: true
  }
});

const emit = defineEmits(['update-stats']);

const chineseText = ref('');
const isLoading = ref(false);
const result = ref(null);

// Hover & selection states
const hoveredTokenId = ref(null);
const selectedToken = ref(null);
const selectedText = ref('');
const dictMatches = ref([]);

// Form editing states
const editForm = reactive({
  key: '',
  vietphrase: '',
  hanViet: '',
  names: ''
});

// Notifications
const notification = reactive({
  show: false,
  message: '',
  type: 'success'
});

const showNotification = (msg, type = 'success') => {
  notification.message = msg;
  notification.type = type;
  notification.show = true;
  setTimeout(() => {
    notification.show = false;
  }, 3000);
};

// Translate function
const translateText = async () => {
  if (!chineseText.value.trim()) return;
  isLoading.value = true;
  selectedToken.value = null;
  selectedText.value = '';
  try {
    const res = await api.translate(
      chineseText.value,
      props.settings.mode,
      props.settings.wrap,
      props.settings.algorithm,
      props.settings.prioritizeNames
    );
    result.value = res;
    showNotification('Dịch thành công!', 'success');
  } catch (error) {
    console.error(error);
    showNotification('Lỗi dịch thuật: ' + (error.response?.data?.detail || error.message), 'danger');
  } finally {
    isLoading.value = false;
  }
};

// Select event in Chinese Textarea
const handleTextareaSelect = (event) => {
  const textarea = event.target;
  const start = textarea.selectionStart;
  const end = textarea.selectionEnd;
  if (start !== end) {
    const text = textarea.value.substring(start, end).trim();
    if (text) {
      selectedToken.value = null;
      selectedText.value = text;
      editForm.key = text;
      editForm.vietphrase = '';
      editForm.hanViet = '';
      editForm.names = '';
      fetchDictMatches(text);
    }
  }
};

// Click token
const selectToken = (token) => {
  if (!token.is_chinese) return;
  selectedText.value = '';
  selectedToken.value = token;
  editForm.key = token.chinese.trim();
  editForm.vietphrase = token.vietphrase.trim();
  editForm.hanViet = token.han_viet.trim();
  editForm.names = token.vietphrase.trim(); // Default names value is the same
  fetchDictMatches(token.chinese.trim());
};

// Fetch dictionary matches for the selected word
const fetchDictMatches = async (word) => {
  try {
    const matches = await api.searchDict(word, '', 10);
    // Filter to only exact matches of the word
    dictMatches.value = matches.filter(m => m.key === word);
    
    // Fill values based on exact matches if present
    const vpMatch = dictMatches.value.find(m => m.dict_type === 'vietphrase');
    if (vpMatch) editForm.vietphrase = vpMatch.value;
    
    const namesMatch = dictMatches.value.find(m => m.dict_type === 'names');
    if (namesMatch) editForm.names = namesMatch.value;

    const hvMatch = dictMatches.value.find(m => m.dict_type === 'han_viet');
    if (hvMatch) editForm.hanViet = hvMatch.value;
  } catch (error) {
    console.error(error);
  }
};

// Check if word exists in a dictionary type
const hasDictType = (type) => {
  return dictMatches.value.some(m => m.dict_type === type);
};

// Update/Add word in dictionary
const saveToDict = async (type) => {
  const key = editForm.key.trim();
  let value = '';
  
  if (type === 'vietphrase') value = editForm.vietphrase.trim();
  else if (type === 'names') value = editForm.names.trim();
  else if (type === 'han_viet') value = editForm.hanViet.trim();
  
  if (!key || !value) {
    showNotification('Từ khóa và nghĩa dịch không được để trống!', 'warning');
    return;
  }
  
  try {
    await api.updateEntry(type, key, value);
    showNotification(`Đã lưu vào từ điển [${type}]`, 'success');
    fetchDictMatches(key);
    emit('update-stats');
  } catch (error) {
    showNotification('Lỗi khi lưu: ' + (error.response?.data?.detail || error.message), 'danger');
  }
};

// Delete word from dictionary
const deleteFromDict = async (type) => {
  const key = editForm.key.trim();
  if (!key) return;
  
  try {
    await api.deleteEntry(type, key);
    showNotification(`Đã xóa khỏi từ điển [${type}]`, 'success');
    fetchDictMatches(key);
    emit('update-stats');
  } catch (error) {
    showNotification('Lỗi khi xóa: ' + (error.response?.data?.detail || error.message), 'danger');
  }
};

// Hotkeys handling
const handleKeyDown = (e) => {
  // If user is typing in form inputs, do not trigger hotkeys
  if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;
  
  if (!editForm.key) return;
  
  if (e.key === 'v' || e.key === 'V') {
    e.preventDefault();
    saveToDict('vietphrase');
  } else if (e.key === 'n' || e.key === 'N') {
    e.preventDefault();
    saveToDict('names');
  } else if (e.key === 'p' || e.key === 'P') {
    e.preventDefault();
    saveToDict('han_viet');
  }
};

onMounted(() => {
  window.addEventListener('keydown', handleKeyDown);
});

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeyDown);
});
</script>

<template>
  <div class="translate-tab flex flex-col gap-4">
    <!-- Notification Toast -->
    <Transition name="fade">
      <div v-if="notification.show" :class="['notification-toast', `toast-${notification.type}`]">
        {{ notification.message }}
      </div>
    </Transition>

    <!-- Top Row: Input Textarea -->
    <div class="glass-panel p-4 flex flex-col gap-4">
      <div class="flex items-center justify-between">
        <h3 class="panel-title">Chữ Trung Quốc (Nguồn)</h3>
        <div class="flex gap-2">
          <button @click="translateText" :disabled="isLoading || !chineseText.trim()" class="btn btn-primary">
            <span v-if="isLoading" class="spinner"></span>
            <span>Dịch văn bản</span>
          </button>
        </div>
      </div>
      <textarea
        v-model="chineseText"
        @select="handleTextareaSelect"
        class="form-textarea source-textarea"
        placeholder="Nhập hoặc dán chữ Hán vào đây để dịch. Kéo chuột bôi đen để chọn cụm từ tự do..."
      ></textarea>
    </div>

    <!-- Middle Row: Interactive 3-Pane translation display -->
    <div v-if="result" class="grid-3 flex-1 min-h-[300px]">
      <!-- 1. Chinese Segment View -->
      <div class="glass-panel p-4 flex flex-col">
        <h4 class="panel-subtitle mb-4 text-muted">Segment Trung Quốc</h4>
        <div class="scroll-pane segment-pane">
          <span v-for="token in result.tokens" :key="'zh-' + token.id" :class="['word-token', token.is_chinese ? 'chinese-word' : 'non-chinese', { 'highlighted': hoveredTokenId === token.id }, { 'sync-highlight': selectedToken?.id === token.id }]" @mouseenter="hoveredTokenId = token.id" @mouseleave="hoveredTokenId = null" @click="selectToken(token)">{{ token.chinese }}</span>
        </div>
      </div>

      <!-- 2. VietPhrase Segment View -->
      <div class="glass-panel p-4 flex flex-col">
        <h4 class="panel-subtitle mb-4 text-muted">VietPhrase</h4>
        <div class="scroll-pane segment-pane">
          <span v-for="token in result.tokens" :key="'vp-' + token.id" :class="['word-token', token.is_chinese ? 'vp-word' : 'non-chinese', { 'highlighted': hoveredTokenId === token.id }, { 'sync-highlight': selectedToken?.id === token.id }]" @mouseenter="hoveredTokenId = token.id" @mouseleave="hoveredTokenId = null" @click="selectToken(token)">{{ token.vietphrase }}</span>
        </div>
      </div>

      <!-- 3. HanViet Segment View -->
      <div class="glass-panel p-4 flex flex-col">
        <h4 class="panel-subtitle mb-4 text-muted">Hán Việt</h4>
        <div class="scroll-pane segment-pane">
          <span v-for="token in result.tokens" :key="'hv-' + token.id" :class="['word-token', token.is_chinese ? 'hv-word' : 'non-chinese', { 'highlighted': hoveredTokenId === token.id }, { 'sync-highlight': selectedToken?.id === token.id }]" @mouseenter="hoveredTokenId = token.id" @mouseleave="hoveredTokenId = null" @click="selectToken(token)">{{ token.han_viet }}</span>
        </div>
      </div>
    </div>

    <!-- Bottom Row: Word details & Dictionary Editor -->
    <div v-if="editForm.key" class="glass-panel p-6 edit-detail-panel">
      <div class="flex justify-between items-center mb-4">
        <h3 class="panel-title flex items-center gap-2">
          <span>Chi tiết từ:</span>
          <span class="highlight-key">{{ editForm.key }}</span>
          <span v-if="selectedText" class="badge badge-warning">Chọn tự do</span>
        </h3>
        
        <!-- Badges for active dictionary existence -->
        <div class="flex gap-2">
          <span :class="['dict-badge', hasDictType('vietphrase') ? 'active' : 'inactive']">VP</span>
          <span :class="['dict-badge', hasDictType('names') ? 'active' : 'inactive']">Names</span>
          <span :class="['dict-badge', hasDictType('han_viet') ? 'active' : 'inactive']">Phần Âm</span>
        </div>
      </div>

      <div class="grid-3 mb-6">
        <!-- 1. VietPhrase Dict Edit Card -->
        <div class="edit-card">
          <div class="card-header flex justify-between">
            <span class="card-title">Từ điển VietPhrase</span>
            <span class="hotkey-tip">Phím tắt: V</span>
          </div>
          <div class="card-body">
            <input type="text" v-model="editForm.vietphrase" class="form-input mb-4" placeholder="Nghĩa dịch VietPhrase">
            <div class="flex gap-2">
              <button @click="saveToDict('vietphrase')" class="btn btn-success flex-1">Lưu VP</button>
              <button @click="deleteFromDict('vietphrase')" v-if="hasDictType('vietphrase')" class="btn btn-danger">Xóa</button>
            </div>
          </div>
        </div>

        <!-- 2. Names Dict Edit Card -->
        <div class="edit-card">
          <div class="card-header flex justify-between">
            <span class="card-title">Từ điển Names (Tên riêng)</span>
            <span class="hotkey-tip">Phím tắt: N</span>
          </div>
          <div class="card-body">
            <input type="text" v-model="editForm.names" class="form-input mb-4" placeholder="Nghĩa dịch Names (viết hoa...)">
            <div class="flex gap-2">
              <button @click="saveToDict('names')" class="btn btn-primary flex-1">Lưu Names</button>
              <button @click="deleteFromDict('names')" v-if="hasDictType('names')" class="btn btn-danger">Xóa</button>
            </div>
          </div>
        </div>

        <!-- 3. HanViet/PhienAm Dict Edit Card -->
        <div class="edit-card">
          <div class="card-header flex justify-between">
            <span class="card-title">Phiên âm Hán Việt</span>
            <span class="hotkey-tip">Phím tắt: P</span>
          </div>
          <div class="card-body">
            <input type="text" v-model="editForm.hanViet" class="form-input mb-4" placeholder="Phiên âm Hán Việt">
            <div class="flex gap-2">
              <button @click="saveToDict('han_viet')" class="btn btn-secondary flex-1">Lưu Hán Việt</button>
              <button @click="deleteFromDict('han_viet')" v-if="hasDictType('han_viet')" class="btn btn-danger">Xóa</button>
            </div>
          </div>
        </div>
      </div>

      <!-- Current values display from search matches -->
      <div v-if="dictMatches.length > 0" class="dict-match-list">
        <h5 class="text-secondary mb-2">Giá trị hiện tại trong từ điển:</h5>
        <div class="flex gap-4">
          <div v-for="match in dictMatches" :key="match.dict_type" class="dict-match-item">
            <span class="dict-match-type">[{{ match.dict_type.toUpperCase() }}]:</span>
            <span class="dict-match-val">{{ match.value }}</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.translate-tab {
  height: 100%;
}

.panel-title {
  font-size: 1.15rem;
  font-weight: 600;
  color: var(--text-primary);
}

.panel-subtitle {
  font-size: 0.95rem;
  font-weight: 500;
  border-bottom: 1px solid var(--border-color);
  padding-bottom: 6px;
}

.source-textarea {
  min-height: 140px;
  max-height: 250px;
  font-family: var(--font-sans);
  font-size: 1.05rem;
  line-height: 1.6;
}

.segment-pane {
  max-height: 380px;
  overflow-y: auto;
  font-size: 1.15rem;
  line-height: 2;
  word-wrap: break-word;
  white-space: pre-wrap;
  padding: 8px;
  border-radius: 6px;
  background: rgba(0, 0, 0, 0.1);
  min-height: 250px;
}

.word-token {
  transition: all var(--transition-fast);
}

.chinese-word, .vp-word, .hv-word {
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
}

.non-chinese {
  color: var(--text-muted);
  cursor: default;
}

.edit-detail-panel {
  border-left: 4px solid var(--primary);
  animation: slideUp 0.3s cubic-bezier(0.16, 1, 0.3, 1);
}

.highlight-key {
  color: var(--accent);
  background: rgba(217, 70, 239, 0.1);
  padding: 2px 8px;
  border-radius: 4px;
  font-family: var(--font-mono);
}

.dict-badge {
  font-size: 0.75rem;
  font-weight: 700;
  padding: 2px 6px;
  border-radius: 4px;
  border: 1px solid;
}
.dict-badge.active {
  background: rgba(16, 185, 129, 0.15);
  color: var(--secondary);
  border-color: var(--secondary);
}
.dict-badge.inactive {
  background: transparent;
  color: var(--text-muted);
  border-color: var(--border-color);
}

.edit-card {
  background: rgba(255, 255, 255, 0.02);
  border: 1px solid var(--border-color);
  border-radius: 8px;
  padding: 12px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.card-title {
  font-size: 0.9rem;
  font-weight: 600;
  color: var(--text-secondary);
}

.hotkey-tip {
  font-size: 0.7rem;
  font-weight: 500;
  color: var(--primary);
  background: var(--primary-glow);
  padding: 1px 5px;
  border-radius: 3px;
}

.dict-match-list {
  border-top: 1px solid var(--border-color);
  padding-top: 12px;
  font-size: 0.85rem;
}

.dict-match-item {
  display: flex;
  gap: 6px;
}

.dict-match-type {
  color: var(--primary);
  font-weight: 600;
}

.dict-match-val {
  color: var(--text-primary);
}

/* Notification Toast */
.notification-toast {
  position: fixed;
  top: 24px;
  right: 24px;
  padding: 12px 24px;
  border-radius: 8px;
  color: white;
  font-weight: 500;
  z-index: 100;
  box-shadow: 0 10px 15px -3px rgba(0,0,0,0.3);
  animation: slideIn 0.2s ease-out;
}
.toast-success { background: var(--secondary); }
.toast-warning { background: var(--warning); color: #000; }
.toast-danger { background: var(--danger); }

/* Animations */
@keyframes slideUp {
  from { transform: translateY(20px); opacity: 0; }
  to { transform: translateY(0); opacity: 1; }
}

@keyframes slideIn {
  from { transform: translateX(50px); opacity: 0; }
  to { transform: translateX(0); opacity: 1; }
}

.fade-enter-active, .fade-leave-active {
  transition: opacity 0.3s;
}
.fade-enter-from, .fade-leave-to {
  opacity: 0;
}

.spinner {
  width: 16px;
  height: 16px;
  border: 2px solid rgba(255, 255, 255, 0.3);
  border-top-color: white;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
  display: inline-block;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.badge {
  font-size: 0.75rem;
  padding: 2px 6px;
  border-radius: 4px;
}
.badge-warning {
  background: var(--warning);
  color: #000;
}
</style>
