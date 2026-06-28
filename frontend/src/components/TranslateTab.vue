<script setup>
import { ref, reactive, watch, onMounted, onUnmounted, computed } from 'vue';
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
const selectedCharStart = ref(null);
const selectedCharEnd = ref(null);
const selectedText = ref('');
const dictMatches = ref([]);
const lookupResult = ref(null); // External lookup (cedict & thieuchuu)

// Popover states
const popoverActive = ref(false);
const popoverX = ref(0);
const popoverY = ref(0);

// Form editing states
const editForm = reactive({
  key: '',
  vietphrase: '',
  hanViet: '',
  names: ''
});

// Summary computed info to show full dict entries or current values
const summaryInfo = computed(() => {
  const vpMatch = dictMatches.value.find(m => m.dict_type === 'vietphrase');
  const namesMatch = dictMatches.value.find(m => m.dict_type === 'names');
  const hvMatch = dictMatches.value.find(m => m.dict_type === 'han_viet');
  
  return {
    phienam: hvMatch ? hvMatch.value : editForm.hanViet,
    vietphrase: vpMatch ? vpMatch.value : editForm.vietphrase,
    name: namesMatch ? namesMatch.value : ''
  };
});

// Character selection helpers
const isCharSelected = (index) => {
  if (selectedCharStart.value === null || selectedCharEnd.value === null) return false;
  const min = Math.min(selectedCharStart.value, selectedCharEnd.value);
  const max = Math.max(selectedCharStart.value, selectedCharEnd.value);
  return index >= min && index <= max;
};

const isTokenSelectedInView = (token) => {
  if (selectedCharStart.value === null || selectedCharEnd.value === null) return false;
  if (!token.is_chinese) return false;
  const min = Math.min(selectedCharStart.value, selectedCharEnd.value);
  const max = Math.max(selectedCharStart.value, selectedCharEnd.value);
  const tokenStart = token.src_start;
  const tokenEnd = token.src_start + token.src_len - 1;
  return (tokenStart <= max && tokenEnd >= min);
};

const getProportionalSuggestions = (min, max) => {
  if (!result.value || !result.value.tokens) return { vp: '', hv: '' };
  
  let vpParts = [];
  let hvParts = [];
  
  // Group selected character indices by token
  const tokenGroups = {};
  for (let i = min; i <= max; i++) {
    const token = result.value.tokens.find(t => {
      if (!t.is_chinese) return false;
      return i >= t.src_start && i < t.src_start + t.src_len;
    });
    if (token) {
      if (!tokenGroups[token.id]) {
        tokenGroups[token.id] = { token, indices: [] };
      }
      tokenGroups[token.id].indices.push(i);
    }
  }
  
  // For each token, extract the sliced words corresponding to the selected indices
  for (const tokenId in tokenGroups) {
    const { token, indices } = tokenGroups[tokenId];
    const tokenMin = Math.min(...indices);
    const tokenMax = Math.max(...indices);
    
    const startCharIdx = tokenMin - token.src_start;
    const endCharIdx = tokenMax - token.src_start;
    
    // VietPhrase
    const vpList = splitWords(token.vietphrase);
    if (vpList.length > 0) {
      let startWordIdx = 0;
      let endWordIdx = 0;
      if (token.src_len > 1) {
        startWordIdx = Math.round((startCharIdx / (token.src_len - 1)) * (vpList.length - 1));
        endWordIdx = Math.round((endCharIdx / (token.src_len - 1)) * (vpList.length - 1));
      }
      startWordIdx = Math.max(0, Math.min(vpList.length - 1, startWordIdx));
      endWordIdx = Math.max(startWordIdx, Math.min(vpList.length - 1, endWordIdx));
      
      vpParts.push(vpList.slice(startWordIdx, endWordIdx + 1).join(' '));
    }
    
    // Hán Việt
    const hvList = splitWords(token.han_viet);
    if (hvList.length > 0) {
      let startWordIdx = 0;
      let endWordIdx = 0;
      if (token.src_len > 1) {
        startWordIdx = Math.round((startCharIdx / (token.src_len - 1)) * (hvList.length - 1));
        endWordIdx = Math.round((endCharIdx / (token.src_len - 1)) * (hvList.length - 1));
      }
      startWordIdx = Math.max(0, Math.min(hvList.length - 1, startWordIdx));
      endWordIdx = Math.max(startWordIdx, Math.min(hvList.length - 1, endWordIdx));
      
      hvParts.push(hvList.slice(startWordIdx, endWordIdx + 1).join(' '));
    }
  }
  
  return {
    vp: vpParts.join(' ').replace(/\s+/g, ' ').trim(),
    hv: hvParts.join(' ').replace(/\s+/g, ' ').trim()
  };
};

// Word splitting and proportional mapping helpers
const splitWords = (text) => {
  if (!text) return [];
  return text.split(/\s+/).filter(w => w.length > 0);
};

const getMappedCharIndex = (token, wordIdx, totalWords) => {
  if (totalWords <= 1) return token.src_start;
  const ratio = wordIdx / (totalWords - 1);
  const offset = Math.round(ratio * (token.src_len - 1));
  return token.src_start + offset;
};

const selectWordUnit = (token, wordIdx, totalWords, event) => {
  const charIdx = getMappedCharIndex(token, wordIdx, totalWords);
  if (event && event.shiftKey && selectedCharStart.value !== null) {
    selectedCharEnd.value = charIdx;
  } else {
    selectedCharStart.value = charIdx;
    selectedCharEnd.value = charIdx;
  }
  updateSelectionFromIndices(event);
};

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

// Clipboard copying state & functions
const copiedState = reactive({
  chinese: false,
  vietphrase: false,
  hanViet: false
});

const copyToClipboard = async (text, successMsg) => {
  try {
    await navigator.clipboard.writeText(text);
    showNotification(successMsg, 'success');
  } catch (err) {
    console.error('Failed to copy text: ', err);
    try {
      const textArea = document.createElement('textarea');
      textArea.value = text;
      textArea.style.position = 'fixed';
      document.body.appendChild(textArea);
      textArea.focus();
      textArea.select();
      document.execCommand('copy');
      document.body.removeChild(textArea);
      showNotification(successMsg, 'success');
    } catch (fallbackErr) {
      showNotification('Không thể sao chép văn bản!', 'danger');
    }
  }
};

const copyVietphrase = () => {
  if (!result.value || !result.value.tokens) return;
  const text = result.value.tokens.map(t => t.vietphrase).join('');
  copyToClipboard(text, 'Đã sao chép VietPhrase!');
  copiedState.vietphrase = true;
  setTimeout(() => {
    copiedState.vietphrase = false;
  }, 2000);
};

const copyHanViet = () => {
  if (!result.value || !result.value.tokens) return;
  const text = result.value.tokens.map(t => t.han_viet).join('');
  copyToClipboard(text, 'Đã sao chép Hán Việt!');
  copiedState.hanViet = true;
  setTimeout(() => {
    copiedState.hanViet = false;
  }, 2000);
};

const copyChinese = () => {
  if (!result.value || !result.value.tokens) return;
  const text = result.value.tokens.map(t => t.chinese).join('');
  copyToClipboard(text, 'Đã sao chép chữ Hán gốc!');
  copiedState.chinese = true;
  setTimeout(() => {
    copiedState.chinese = false;
  }, 2000);
};


// Translate function
const translateText = async (keepSelection = false) => {
  if (!chineseText.value.trim()) return;
  isLoading.value = true;
  if (!keepSelection) {
    selectedCharStart.value = null;
    selectedCharEnd.value = null;
    selectedText.value = '';
    lookupResult.value = null;
    popoverActive.value = false;
  }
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
    if (keepSelection && editForm.key) {
      fetchDictMatches(editForm.key);
      fetchExternalDict(editForm.key);
    }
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
      selectedCharStart.value = null;
      selectedCharEnd.value = null;
      selectedText.value = text;
      editForm.key = text;
      editForm.vietphrase = '';
      editForm.hanViet = '';
      editForm.names = '';
      popoverActive.value = false;
      fetchDictMatches(text);
      fetchExternalDict(text);
    }
  }
};

// Select character at index
const selectChar = (index, event) => {
  if (event && event.shiftKey && selectedCharStart.value !== null) {
    selectedCharEnd.value = index;
  } else {
    selectedCharStart.value = index;
    selectedCharEnd.value = index;
  }
  updateSelectionFromIndices(event);
};

// Select token range mapping to character indices
const selectToken = (token, event) => {
  if (!token.is_chinese) return;
  
  const startIdx = token.src_start;
  const endIdx = token.src_start + token.src_len - 1;
  
  if (event && event.shiftKey && selectedCharStart.value !== null) {
    selectedCharEnd.value = endIdx;
  } else {
    selectedCharStart.value = startIdx;
    selectedCharEnd.value = endIdx;
  }
  updateSelectionFromIndices(event);
};

// Update selection state and fetch dict matches from indices
const updateSelectionFromIndices = (event) => {
  const min = Math.min(selectedCharStart.value, selectedCharEnd.value);
  const max = Math.max(selectedCharStart.value, selectedCharEnd.value);
  
  const targetWord = chineseText.value.substring(min, max + 1);
  const suggestions = getProportionalSuggestions(min, max);
  
  editForm.key = targetWord;
  editForm.vietphrase = suggestions.vp;
  editForm.hanViet = suggestions.hv;
  editForm.names = suggestions.vp;
  
  selectedText.value = (min !== max) ? 'range' : '';
  
  fetchDictMatches(targetWord);
  fetchExternalDict(targetWord);
  
  // Position popover
  if (event && event.currentTarget) {
    const rect = event.currentTarget.getBoundingClientRect();
    popoverX.value = rect.left + window.scrollX;
    popoverY.value = rect.bottom + window.scrollY + 8;
    
    const popoverWidth = 360;
    if (popoverX.value + popoverWidth > window.innerWidth) {
      popoverX.value = window.innerWidth - popoverWidth - 16;
    }
    if (popoverX.value < 16) {
      popoverX.value = 16;
    }
    popoverActive.value = true;
  }
};

// Fetch dictionary matches for the selected word
const fetchDictMatches = async (word) => {
  try {
    const matches = await api.searchDict(word, '', 10);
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

// Fetch CC-CEDICT and ThieuChuu lookup information
const fetchExternalDict = async (word) => {
  if (!word) {
    lookupResult.value = null;
    return;
  }
  try {
    const res = await api.lookupDict(word);
    lookupResult.value = res;
  } catch (error) {
    console.error('Lỗi khi tra từ điển phụ:', error);
    lookupResult.value = null;
  }
};

// Input event handler when manually typing Chinese key
const onKeyInput = () => {
  const key = editForm.key.trim();
  if (key) {
    fetchDictMatches(key);
    fetchExternalDict(key);
  } else {
    dictMatches.value = [];
    lookupResult.value = null;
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

// Quick save from popover and automatically re-translate
const saveToDictQuick = async (type) => {
  const key = editForm.key.trim();
  let value = '';
  
  if (type === 'vietphrase') value = editForm.vietphrase.trim();
  else if (type === 'names') value = editForm.names.trim();
  else if (type === 'han_viet') value = editForm.hanViet.trim();
  
  if (!key || !value) {
    showNotification('Nghĩa dịch không được để trống!', 'warning');
    return;
  }
  
  try {
    await api.updateEntry(type, key, value);
    showNotification(`Đã lưu vào từ điển [${type}]`, 'success');
    fetchDictMatches(key);
    emit('update-stats');
    
    // Automatically re-translate text to update segments instantly
    translateText(true);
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

// Quick delete from popover and automatically re-translate
const deleteFromDictQuick = async (type) => {
  const key = editForm.key.trim();
  if (!key) return;
  
  try {
    await api.deleteEntry(type, key);
    showNotification(`Đã xóa khỏi từ điển [${type}]`, 'success');
    fetchDictMatches(key);
    emit('update-stats');
    
    // Automatically re-translate text to update segments instantly
    translateText(true);
  } catch (error) {
    showNotification('Lỗi khi xóa: ' + (error.response?.data?.detail || error.message), 'danger');
  }
};

// Parse Thiều Chửu formatting into clean array of lines
const formatExplanation = (explanation) => {
  if (!explanation) return [];
  return explanation
    .split('\n')
    .map(line => line.replace(/^\t+/, '').trim())
    .filter(line => line.length > 0);
};

// Hotkeys handling
const handleKeyDown = (e) => {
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

// Close popover if clicked outside
const closePopoverOnOutsideClick = (e) => {
  if (popoverActive.value) {
    const popoverEl = document.querySelector('.quick-popover');
    const isTokenClick = e.target.classList.contains('word-token');
    if (popoverEl && !popoverEl.contains(e.target) && !isTokenClick) {
      popoverActive.value = false;
    }
  }
};

onMounted(() => {
  window.addEventListener('keydown', handleKeyDown);
  document.addEventListener('click', closePopoverOnOutsideClick);
});

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeyDown);
  document.removeEventListener('click', closePopoverOnOutsideClick);
});
</script>

<template>
  <div class="translate-tab flex flex-col gap-4 relative">
    <!-- Notification Toast -->
    <Transition name="fade">
      <div v-if="notification.show" :class="['notification-toast', `toast-${notification.type}`]">
        {{ notification.message }}
      </div>
    </Transition>

    <!-- Floating Quick Editor Popover -->
    <div 
      v-if="popoverActive" 
      class="quick-popover glass-panel p-4" 
      :style="{ top: popoverY + 'px', left: popoverX + 'px' }"
    >
      <div class="popover-header flex items-center justify-between mb-3 border-b border-color pb-2">
        <span class="popover-title font-semibold text-accent flex items-center gap-1 text-sm">
          <svg xmlns="http://www.w3.org/2000/svg" class="w-4 h-4 text-accent" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z" />
          </svg>
          <span>Sửa nhanh: "{{ editForm.key }}"</span>
        </span>
        <button @click="popoverActive = false" class="btn-close-popover" title="Đóng">
          <svg xmlns="http://www.w3.org/2000/svg" class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
          </svg>
        </button>
      </div>

      <!-- Key Customization inside Popover -->
      <div class="mb-3">
        <label class="text-xs text-muted block mb-1">Chữ Hán gốc:</label>
        <input 
          type="text" 
          v-model="editForm.key" 
          class="form-input form-input-sm font-mono text-sm w-full"
          @input="onKeyInput"
          placeholder="Chữ Hán"
        >
      </div>

      <!-- Quick Edit Fields -->
      <div class="popover-fields flex flex-col gap-3">
        <!-- 1. VietPhrase -->
        <div class="popover-field-group">
          <div class="flex justify-between items-center mb-1">
            <span class="text-xs text-muted font-medium">VietPhrase:</span>
            <span v-if="hasDictType('vietphrase')" class="badge badge-success text-[10px] py-0 px-1">Đã có</span>
          </div>
          <div class="flex gap-1">
            <input type="text" v-model="editForm.vietphrase" class="form-input form-input-sm text-sm flex-1" placeholder="Nghĩa dịch VietPhrase">
            <button @click="saveToDictQuick('vietphrase')" class="btn btn-sm btn-success py-1 px-2 text-xs">Lưu</button>
          </div>
        </div>

        <!-- 2. Name -->
        <div class="popover-field-group">
          <div class="flex justify-between items-center mb-1">
            <span class="text-xs text-muted font-medium">Tên riêng (Names):</span>
            <span v-if="hasDictType('names')" class="badge badge-primary text-[10px] py-0 px-1">Đã có</span>
          </div>
          <div class="flex gap-1">
            <input type="text" v-model="editForm.names" class="form-input form-input-sm text-sm flex-1" placeholder="Dịch tên riêng (viết hoa...)">
            <button @click="saveToDictQuick('names')" class="btn btn-sm btn-primary py-1 px-2 text-xs">Lưu</button>
          </div>
        </div>

        <!-- 3. HanViet -->
        <div class="popover-field-group">
          <div class="flex justify-between items-center mb-1">
            <span class="text-xs text-muted font-medium">Phiên âm:</span>
            <span v-if="hasDictType('han_viet')" class="badge badge-secondary text-[10px] py-0 px-1">Đã có</span>
          </div>
          <div class="flex gap-1">
            <input type="text" v-model="editForm.hanViet" class="form-input form-input-sm text-sm flex-1" placeholder="Phiên âm Hán Việt">
            <button @click="saveToDictQuick('han_viet')" class="btn btn-sm btn-secondary py-1 px-2 text-xs">Lưu</button>
          </div>
        </div>
      </div>

      <!-- Delete quick buttons if exists -->
      <div v-if="dictMatches.length > 0" class="flex gap-1 justify-end mt-3 pt-2 border-t border-color">
        <button 
          v-for="match in dictMatches" 
          :key="'del-'+match.dict_type" 
          @click="deleteFromDictQuick(match.dict_type)"
          class="btn-delete-quick text-[10px]"
        >
          Xóa {{ match.dict_type === 'vietphrase' ? 'VP' : match.dict_type === 'names' ? 'Names' : 'HV' }}
        </button>
      </div>
    </div>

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
        <div class="panel-header-row">
          <h4 class="panel-subtitle text-muted">Segment Trung Quốc</h4>
          <button @click="copyChinese" class="btn-copy" :class="{ 'copied': copiedState.chinese }" title="Sao chép chữ Hán gốc">
            <svg v-if="!copiedState.chinese" xmlns="http://www.w3.org/2000/svg" class="icon-copy" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 5H6a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2v-1M8 5a2 2 0 002 2h2a2 2 0 002-2M8 5a2 2 0 012-2h2a2 2 0 012 2m0 0h2a2 2 0 012 2v3m2 4H10m0 0l3-3m-3 3l3 3" />
            </svg>
            <svg v-else xmlns="http://www.w3.org/2000/svg" class="icon-copy" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" />
            </svg>
            <span>{{ copiedState.chinese ? 'Đã sao chép' : 'Sao chép' }}</span>
          </button>
        </div>
        <div class="scroll-pane segment-pane">
          <template v-for="token in result.tokens" :key="'zh-' + token.id">
            <br v-if="token.chinese === '\n' || token.chinese === '\r\n'">
            <template v-else-if="token.is_chinese">
              <span 
                v-for="(char, charIdx) in token.chinese" 
                :key="'zh-char-' + token.id + '-' + charIdx"
                class="word-token char-token"
                :class="{
                  'highlighted': hoveredTokenId === token.id,
                  'sync-highlight': isCharSelected(token.src_start + charIdx)
                }"
                @mouseenter="hoveredTokenId = token.id"
                @mouseleave="hoveredTokenId = null"
                @click.stop="selectChar(token.src_start + charIdx, $event)"
              >{{ char }}</span>
            </template>
            <span 
              v-else 
              class="word-token non-chinese"
              :class="{
                'highlighted': hoveredTokenId === token.id,
                'sync-highlight': isCharSelected(token.src_start)
              }"
              @mouseenter="hoveredTokenId = token.id"
              @mouseleave="hoveredTokenId = null"
              @click.stop="selectChar(token.src_start, $event)"
            >{{ token.chinese }}</span>
          </template>
        </div>
      </div>

      <!-- 2. VietPhrase Segment View -->
      <div class="glass-panel p-4 flex flex-col">
        <div class="panel-header-row">
          <h4 class="panel-subtitle text-muted">VietPhrase</h4>
          <button @click="copyVietphrase" class="btn-copy" :class="{ 'copied': copiedState.vietphrase }" title="Sao chép VietPhrase">
            <svg v-if="!copiedState.vietphrase" xmlns="http://www.w3.org/2000/svg" class="icon-copy" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 5H6a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2v-1M8 5a2 2 0 002 2h2a2 2 0 002-2M8 5a2 2 0 012-2h2a2 2 0 012 2m0 0h2a2 2 0 012 2v3m2 4H10m0 0l3-3m-3 3l3 3" />
            </svg>
            <svg v-else xmlns="http://www.w3.org/2000/svg" class="icon-copy" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" />
            </svg>
            <span>{{ copiedState.vietphrase ? 'Đã sao chép' : 'Sao chép' }}</span>
          </button>
        </div>
        <div class="scroll-pane segment-pane">
          <template v-for="token in result.tokens" :key="'vp-' + token.id">
            <br v-if="token.chinese === '\n' || token.chinese === '\r\n'">
            <template v-else-if="token.is_chinese">
              <template v-for="(word, wordIdx) in splitWords(token.vietphrase)" :key="'vp-w-' + token.id + '-' + wordIdx">
                <span 
                  class="word-token vp-word"
                  :class="{
                    'highlighted': hoveredTokenId === token.id,
                    'sync-highlight': isCharSelected(getMappedCharIndex(token, wordIdx, splitWords(token.vietphrase).length))
                  }"
                  @mouseenter="hoveredTokenId = token.id"
                  @mouseleave="hoveredTokenId = null"
                  @click.stop="selectWordUnit(token, wordIdx, splitWords(token.vietphrase).length, $event)"
                >{{ word }}</span>
                <span v-if="wordIdx < splitWords(token.vietphrase).length - 1" class="space-separator"> </span>
              </template>
            </template>
            <span 
              v-else 
              class="word-token non-chinese"
              :class="{
                'highlighted': hoveredTokenId === token.id,
                'sync-highlight': isCharSelected(token.src_start)
              }"
              @mouseenter="hoveredTokenId = token.id"
              @mouseleave="hoveredTokenId = null"
              @click.stop="selectChar(token.src_start, $event)"
            >{{ token.vietphrase }}</span>
          </template>
        </div>
      </div>

      <!-- 3. HanViet Segment View -->
      <div class="glass-panel p-4 flex flex-col">
        <div class="panel-header-row">
          <h4 class="panel-subtitle text-muted">Hán Việt</h4>
          <button @click="copyHanViet" class="btn-copy" :class="{ 'copied': copiedState.hanViet }" title="Sao chép Hán Việt">
            <svg v-if="!copiedState.hanViet" xmlns="http://www.w3.org/2000/svg" class="icon-copy" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 5H6a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2v-1M8 5a2 2 0 002 2h2a2 2 0 002-2M8 5a2 2 0 012-2h2a2 2 0 012 2m0 0h2a2 2 0 012 2v3m2 4H10m0 0l3-3m-3 3l3 3" />
            </svg>
            <svg v-else xmlns="http://www.w3.org/2000/svg" class="icon-copy" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" />
            </svg>
            <span>{{ copiedState.hanViet ? 'Đã sao chép' : 'Sao chép' }}</span>
          </button>
        </div>
        <div class="scroll-pane segment-pane">
          <template v-for="token in result.tokens" :key="'hv-' + token.id">
            <br v-if="token.chinese === '\n' || token.chinese === '\r\n'">
            <template v-else-if="token.is_chinese">
              <template v-for="(word, wordIdx) in splitWords(token.han_viet)" :key="'hv-w-' + token.id + '-' + wordIdx">
                <span 
                  class="word-token hv-word"
                  :class="{
                    'highlighted': hoveredTokenId === token.id,
                    'sync-highlight': isCharSelected(getMappedCharIndex(token, wordIdx, splitWords(token.han_viet).length))
                  }"
                  @mouseenter="hoveredTokenId = token.id"
                  @mouseleave="hoveredTokenId = null"
                  @click.stop="selectWordUnit(token, wordIdx, splitWords(token.han_viet).length, $event)"
                >{{ word }}</span>
                <span v-if="wordIdx < splitWords(token.han_viet).length - 1" class="space-separator"> </span>
              </template>
            </template>
            <span 
              v-else 
              class="word-token non-chinese"
              :class="{
                'highlighted': hoveredTokenId === token.id,
                'sync-highlight': isCharSelected(token.src_start)
              }"
              @mouseenter="hoveredTokenId = token.id"
              @mouseleave="hoveredTokenId = null"
              @click.stop="selectChar(token.src_start, $event)"
            >{{ token.han_viet }}</span>
          </template>
        </div>
      </div>
    </div>

    <!-- Bottom Row: Word details & Dictionary Editor -->
    <div v-if="editForm.key" class="glass-panel p-6 edit-detail-panel">
      
      <!-- Upper part: Chinese Key Edit & Badges -->
      <div class="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 mb-6 pb-4 border-b border-color">
        <div class="flex-1 w-full">
          <label class="form-label text-muted mb-1 block text-sm">Từ khóa chữ Hán gốc (Có thể sửa đổi tự do để tùy biến):</label>
          <div class="flex gap-2">
            <input 
              type="text" 
              v-model="editForm.key" 
              class="form-input font-mono text-lg text-accent w-full max-w-md" 
              placeholder="Từ khóa chữ Hán"
              @input="onKeyInput"
            >
            <span v-if="selectedText === 'range'" class="badge badge-warning flex items-center justify-center">Gộp cụm từ</span>
            <span v-else-if="selectedText" class="badge badge-warning flex items-center justify-center">Bôi đen tự do</span>
          </div>
        </div>
        
        <!-- Badges for active dictionary existence -->
        <div class="flex gap-2 self-end">
          <span :class="['dict-badge', hasDictType('vietphrase') ? 'active' : 'inactive']">VP</span>
          <span :class="['dict-badge', hasDictType('names') ? 'active' : 'inactive']">Names</span>
          <span :class="['dict-badge', hasDictType('han_viet') ? 'active' : 'inactive']">Phiên Âm</span>
        </div>
      </div>

      <!-- Word Info Summary (original, phienam, full vp, name) -->
      <div class="word-info-summary glass-panel p-4 mb-6 grid-4">
        <div class="summary-item">
          <span class="summary-label text-muted text-xs block mb-1">Chữ Hán gốc (Original)</span>
          <span class="summary-val font-mono text-lg text-accent font-semibold">{{ editForm.key }}</span>
        </div>
        <div class="summary-item">
          <span class="summary-label text-muted text-xs block mb-1">Phiên âm (Phienam)</span>
          <span class="summary-val text-primary text-base font-medium">{{ summaryInfo.phienam || 'Chưa có' }}</span>
        </div>
        <div class="summary-item">
          <span class="summary-label text-muted text-xs block mb-1">VietPhrase đầy đủ (Full VP)</span>
          <span class="summary-val text-success text-base font-medium">{{ summaryInfo.vietphrase || 'Chưa có' }}</span>
        </div>
        <div class="summary-item">
          <span class="summary-label text-muted text-xs block mb-1">Tên riêng (Name)</span>
          <span class="summary-val text-warning text-base font-medium">{{ summaryInfo.name || 'Chưa có' }}</span>
        </div>
      </div>

      <!-- Editors Row -->
      <div class="grid-3 mb-6">
        <!-- 1. VietPhrase Dict Edit Card -->
        <div class="edit-card">
          <div class="card-header flex justify-between">
            <span class="card-title font-semibold text-sm">Từ điển VietPhrase</span>
            <span class="hotkey-tip">Phím tắt: V</span>
          </div>
          <div class="card-body mt-2">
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
            <span class="card-title font-semibold text-sm">Từ điển Names (Tên riêng)</span>
            <span class="hotkey-tip">Phím tắt: N</span>
          </div>
          <div class="card-body mt-2">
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
            <span class="card-title font-semibold text-sm">Phiên âm Hán Việt</span>
            <span class="hotkey-tip">Phím tắt: P</span>
          </div>
          <div class="card-body mt-2">
            <input type="text" v-model="editForm.hanViet" class="form-input mb-4" placeholder="Phiên âm Hán Việt">
            <div class="flex gap-2">
              <button @click="saveToDict('han_viet')" class="btn btn-secondary flex-1">Lưu Hán Việt</button>
              <button @click="deleteFromDict('han_viet')" v-if="hasDictType('han_viet')" class="btn btn-danger">Xóa</button>
            </div>
          </div>
        </div>
      </div>

      <!-- Current values display from search matches -->
      <div v-if="dictMatches.length > 0" class="dict-match-list mb-6">
        <h5 class="text-secondary mb-2 text-xs font-semibold uppercase tracking-wider">Giá trị hiện tại trong từ điển:</h5>
        <div class="flex flex-wrap gap-4">
          <div v-for="match in dictMatches" :key="match.dict_type" class="dict-match-item bg-dark-opacity py-1 px-3 rounded border border-color">
            <span class="dict-match-type font-semibold text-xs text-primary mr-1">[{{ match.dict_type.toUpperCase() }}]:</span>
            <span class="dict-match-val text-sm font-medium">{{ match.value }}</span>
          </div>
        </div>
      </div>

      <!-- External Dictionary Lookup Results (CC-CEDICT & Thiều Chửu) Redesigned -->
      <div v-if="lookupResult" class="external-dict-section mt-6 border-t border-color pt-6">
        <h4 class="section-title mb-4 flex items-center gap-2 text-primary font-semibold text-base">
          <svg xmlns="http://www.w3.org/2000/svg" class="icon-dict w-5 h-5 text-primary" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
          </svg>
          <span>Tra cứu từ điển bổ sung</span>
        </h4>
        
        <!-- Whole Word Definition Card -->
        <div class="whole-word-dict mb-6 glass-panel p-4 bg-dark-opacity">
          <h5 class="text-accent mb-3 flex items-center gap-2 border-b border-color pb-2">
            <span class="badge badge-primary text-xs py-0.5 px-2">Cả cụm</span>
            <span class="font-mono text-xl font-bold">{{ lookupResult.query }}</span>
          </h5>
          
          <div class="grid-2-cols gap-6">
            <!-- Whole Word CEDICT -->
            <div class="cedict-block">
              <span class="dict-block-header">CC-CEDICT (MDBG)</span>
              <div v-if="lookupResult.whole_word.cedict && lookupResult.whole_word.cedict.length > 0" class="cedict-entries mt-2">
                <table class="dict-cell-table">
                  <tbody>
                    <tr v-for="(entry, index) in lookupResult.whole_word.cedict" :key="'cedict-w-'+index">
                      <td width="30%" class="font-semibold text-warning text-sm font-sans">
                        {{ entry.pinyin }}
                        <div class="text-[10px] text-muted font-normal mt-0.5">Phồn: {{ entry.traditional }}</div>
                      </td>
                      <td class="text-secondary text-sm">
                        <div v-for="(m, mi) in entry.meanings" :key="mi" class="mb-1 flex items-start gap-1">
                          <span class="text-accent">•</span>
                          <span>{{ m }}</span>
                        </div>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <div v-else class="text-muted text-sm mt-2 italic">Không tìm thấy cụm từ trong CC-CEDICT.</div>
            </div>
            
            <!-- Whole Word ThieuChuu -->
            <div class="thieuchuu-block">
              <span class="dict-block-header">Từ điển Thiều Chửu</span>
              <div v-if="lookupResult.whole_word.thieuchuu" class="thieuchuu-entry mt-2">
                <div class="flex items-center gap-2 mb-3 bg-black-opacity p-2 rounded">
                  <span class="text-success font-bold text-xl">{{ lookupResult.whole_word.thieuchuu.pronunciation }}</span>
                  <span class="text-warning text-sm font-medium">[{{ lookupResult.whole_word.thieuchuu.pinyin }}]</span>
                </div>
                <div class="dict-timeline pl-2 border-l border-color-glow">
                  <div 
                    v-for="(line, li) in formatExplanation(lookupResult.whole_word.thieuchuu.explanation)" 
                    :key="'tc-w-'+li"
                    class="dict-timeline-item"
                  >
                    <div class="dict-index-badge">{{ li + 1 }}</div>
                    <div class="dict-meaning-text">{{ line }}</div>
                  </div>
                </div>
              </div>
              <div v-else class="text-muted text-sm mt-2 italic">Không tìm thấy cụm từ trong Thiều Chửu.</div>
            </div>
          </div>
        </div>
        
        <!-- Individual Character Definitions Grid -->
        <div v-if="lookupResult.characters && lookupResult.characters.length > 0" class="character-dict">
          <h5 class="text-secondary mb-3 text-sm font-semibold uppercase tracking-wider">Chi tiết từng chữ đơn trong cụm từ:</h5>
          <div class="grid-2-cols gap-4">
            <div v-for="c in lookupResult.characters" :key="c.char" class="char-dict-item glass-panel p-4 bg-black-opacity">
              <h6 class="text-accent font-mono text-xl mb-3 border-b border-color pb-1 flex items-center gap-2 justify-between">
                <div class="flex items-center gap-2">
                  <span class="char-circle flex items-center justify-center font-bold">{{ c.char }}</span>
                  <span v-if="c.thieuchuu" class="text-success text-base font-bold font-sans">{{ c.thieuchuu.pronunciation }}</span>
                </div>
                <span v-if="c.thieuchuu" class="text-warning text-xs font-medium font-sans">[{{ c.thieuchuu.pinyin }}]</span>
              </h6>
              
              <div class="grid-2-cols gap-4">
                <!-- Character CEDICT -->
                <div class="cedict-block">
                  <span class="dict-source-label-sub">CC-CEDICT</span>
                  <div v-if="c.cedict && c.cedict.length > 0" class="cedict-entries mt-1">
                    <div v-for="(entry, index) in c.cedict" :key="'cedict-c-'+index" class="mb-2 pb-1 border-b border-dashed border-color last:border-0">
                      <div class="text-warning text-xs font-semibold mb-1">[{{ entry.pinyin }}]</div>
                      <div v-for="(m, mi) in entry.meanings" :key="mi" class="text-xs text-secondary mb-0.5 ml-1 flex items-start gap-1">
                        <span>-</span>
                        <span>{{ m }}</span>
                      </div>
                    </div>
                  </div>
                  <div v-else class="text-muted text-xs mt-1 italic">Không có trong CC-CEDICT.</div>
                </div>
                
                <!-- Character ThieuChuu -->
                <div class="thieuchuu-block">
                  <span class="dict-source-label-sub">Thiều Chửu</span>
                  <div v-if="c.thieuchuu" class="thieuchuu-entry mt-1">
                    <div class="dict-timeline pl-1 border-l border-color">
                      <div 
                        v-for="(line, li) in formatExplanation(c.thieuchuu.explanation).slice(0, 5)" 
                        :key="'tc-c-'+li"
                        class="dict-timeline-item"
                      >
                        <div class="dict-index-badge !w-4 !h-4 !text-[9px]">{{ li + 1 }}</div>
                        <div class="dict-meaning-text !text-[11px]">{{ line }}</div>
                      </div>
                      <div v-if="formatExplanation(c.thieuchuu.explanation).length > 5" class="text-[10px] text-muted italic mt-1 pl-1">
                        ... và {{ formatExplanation(c.thieuchuu.explanation).length - 5 }} nghĩa khác
                      </div>
                    </div>
                  </div>
                  <div v-else class="text-muted text-xs mt-1 italic">Không có trong Thiều Chửu.</div>
                </div>
              </div>
            </div>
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

.border-b {
  border-bottom: 1px solid var(--border-color);
}
.border-t {
  border-top: 1px solid var(--border-color);
}

.border-color {
  border-color: var(--border-color);
}

.panel-title {
  font-size: 1.15rem;
  font-weight: 600;
  color: var(--text-primary);
}

.panel-subtitle {
  font-size: 0.95rem;
  font-weight: 500;
}

.panel-header-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-bottom: 1px solid var(--border-color);
  padding-bottom: 8px;
  margin-bottom: 16px;
}

.btn-copy {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  background: rgba(99, 102, 241, 0.1);
  border: 1px solid rgba(99, 102, 241, 0.2);
  color: var(--primary);
  padding: 4px 10px;
  border-radius: 6px;
  font-size: 0.75rem;
  font-weight: 600;
  cursor: pointer;
  transition: all var(--transition-fast);
}

.btn-copy:hover {
  background: var(--primary);
  color: white;
  border-color: var(--primary);
  box-shadow: 0 0 10px var(--primary-glow);
}

.btn-copy.copied {
  background: rgba(16, 185, 129, 0.15);
  border-color: rgba(16, 185, 129, 0.3);
  color: var(--secondary);
}

.btn-copy.copied:hover {
  background: var(--secondary);
  color: white;
  border-color: var(--secondary);
  box-shadow: 0 0 10px var(--secondary-glow);
}

.icon-copy {
  width: 14px;
  height: 14px;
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
  background: rgba(0, 0, 0, 0.15);
  min-height: 250px;
}

.word-token {
  transition: all var(--transition-fast);
}

.chinese-word, .vp-word, .hv-word {
  border-bottom: 1px solid rgba(255, 255, 255, 0.15);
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

/* Floating Quick Editor Popover */
.quick-popover {
  position: absolute;
  z-index: 999;
  width: 360px;
  background: var(--bg-dark);
  border: 1px solid var(--border-color-glow);
  animation: slideUp 0.15s cubic-bezier(0.16, 1, 0.3, 1);
}

.btn-close-popover {
  background: transparent;
  border: none;
  color: var(--text-muted);
  cursor: pointer;
  padding: 4px;
  border-radius: 4px;
  transition: all var(--transition-fast);
  display: flex;
  align-items: center;
  justify-content: center;
}

.btn-close-popover:hover {
  color: var(--danger);
  background: rgba(239, 68, 68, 0.1);
}

.form-input-sm {
  padding: 6px 10px;
  font-size: 0.85rem;
}

.btn-sm {
  padding: 6px 12px;
  font-size: 0.8rem;
}

.btn-delete-quick {
  background: rgba(239, 68, 68, 0.1);
  border: 1px solid rgba(239, 68, 68, 0.2);
  color: var(--danger);
  padding: 2px 6px;
  border-radius: 4px;
  cursor: pointer;
  transition: all var(--transition-fast);
}

.btn-delete-quick:hover {
  background: var(--danger);
  color: white;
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
  z-index: 1000;
  box-shadow: 0 10px 15px -3px rgba(0,0,0,0.3);
  animation: slideIn 0.2s ease-out;
}
.toast-success { background: var(--secondary); }
.toast-warning { background: var(--warning); color: #000; }
.toast-danger { background: var(--danger); }

/* Word Info Summary */
.word-info-summary {
  background: rgba(255, 255, 255, 0.02);
}
.grid-4 {
  display: grid;
  grid-template-columns: repeat(1, minmax(0, 1fr));
  gap: 16px;
}
@media (min-width: 768px) {
  .grid-4 {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}
.summary-item {
  border-left: 2px solid var(--border-color);
  padding-left: 12px;
}

/* External dictionary section styling */
.grid-2-cols {
  display: grid;
  grid-template-columns: repeat(1, minmax(0, 1fr));
  gap: 16px;
}
@media (min-width: 768px) {
  .grid-2-cols {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.dict-source-label {
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--primary);
  text-transform: uppercase;
  letter-spacing: 0.05em;
  display: block;
}

.dict-source-label-sub {
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--primary);
  display: block;
  border-bottom: 1px solid var(--border-color);
  padding-bottom: 2px;
  margin-bottom: 6px;
}

.bg-dark-opacity {
  background: rgba(0, 0, 0, 0.2);
}

.bg-black-opacity {
  background: rgba(0, 0, 0, 0.4);
}

.white-space-pre-wrap {
  white-space: pre-wrap;
}

.char-dict-item {
  border-left: 3px solid var(--accent);
}

.char-circle {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: rgba(217, 70, 239, 0.15);
  border: 1px solid rgba(217, 70, 239, 0.3);
  display: inline-flex;
}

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
.badge-primary {
  background: var(--primary);
  color: #fff;
}
</style>

