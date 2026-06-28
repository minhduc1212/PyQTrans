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
  if (event && event.shiftKey) {
    if (selectedCharStart.value === null) {
      selectedCharStart.value = charIdx;
    }
    selectedCharEnd.value = charIdx;
  } else {
    // Normal click (and Ctrl-click): Select the entire token (cụm)
    selectedCharStart.value = token.src_start;
    selectedCharEnd.value = token.src_start + token.src_len - 1;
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
  const token = result.value?.tokens?.find(t => index >= t.src_start && index < t.src_start + t.src_len);
  
  if (event && event.shiftKey) {
    if (selectedCharStart.value === null) {
      selectedCharStart.value = index;
    }
    selectedCharEnd.value = index;
  } else if (token) {
    // Normal click (and Ctrl-click): Select the entire token (cụm)
    selectedCharStart.value = token.src_start;
    selectedCharEnd.value = token.src_start + token.src_len - 1;
  } else {
    // Select only this single character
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
  // Fallback for single characters is Hán Việt, otherwise proportional VietPhrase
  if (targetWord.length === 1) {
    editForm.vietphrase = suggestions.hv;
  } else {
    editForm.vietphrase = suggestions.vp;
  }
  editForm.hanViet = suggestions.hv;
  editForm.names = ''; // Do NOT prefill names, leave empty unless database match found
  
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
    // Search exact matches only to prevent phrase matches from drowning out single character keys
    const matches = await api.searchDict(word, '', 100, true);
    dictMatches.value = matches;
    
    // Clear custom form fields first so stale values do not persist
    editForm.vietphrase = '';
    editForm.names = '';
    editForm.hanViet = '';

    // Fill values based on exact matches if present
    const vpMatch = matches.find(m => m.dict_type === 'vietphrase');
    if (vpMatch) {
      editForm.vietphrase = vpMatch.value;
    } else {
      const suggestions = getProportionalSuggestions(selectedCharStart.value, selectedCharEnd.value);
      if (word.length === 1) {
        editForm.vietphrase = suggestions.hv;
      } else {
        editForm.vietphrase = suggestions.vp;
      }
    }
    
    const namesMatch = matches.find(m => m.dict_type === 'names');
    if (namesMatch) {
      editForm.names = namesMatch.value;
    } else {
      editForm.names = '';
    }

    const hvMatch = matches.find(m => m.dict_type === 'han_viet');
    if (hvMatch) {
      editForm.hanViet = hvMatch.value;
    } else {
      const suggestions = getProportionalSuggestions(selectedCharStart.value, selectedCharEnd.value);
      editForm.hanViet = suggestions.hv;
    }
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

const canTranslate = computed(() => !!chineseText.value.trim());

defineExpose({
  translateText,
  isLoading,
  canTranslate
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
        <span class="popover-title font-bold text-accent flex items-center gap-1 text-[11px] uppercase tracking-wider">
          <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" class="text-accent"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"></path><path d="M18.5 2.5a2.121 2.121 0 1 1 3 3L12 15l-4 1 1-4z"></path></svg>
          <span>Sửa nhanh: "{{ editForm.key }}"</span>
        </span>
        <button @click="popoverActive = false" class="btn-close-popover" title="Đóng">
          <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line></svg>
        </button>
      </div>

      <!-- Key Customization inside Popover -->
      <div class="mb-3">
        <label class="text-[10px] text-muted font-bold block mb-1 uppercase tracking-wider">Chữ Hán gốc:</label>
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
            <span class="text-[10px] text-muted font-bold uppercase tracking-wider">VietPhrase:</span>
            <span v-if="hasDictType('vietphrase')" class="badge-status-dict">Đã có</span>
          </div>
          <div class="flex gap-1">
            <input type="text" v-model="editForm.vietphrase" class="form-input form-input-sm text-sm flex-1" placeholder="Nghĩa dịch VietPhrase">
            <button @click="saveToDictQuick('vietphrase')" class="btn btn-sm btn-primary">Lưu</button>
          </div>
        </div>

        <!-- 2. Name -->
        <div class="popover-field-group">
          <div class="flex justify-between items-center mb-1">
            <span class="text-[10px] text-muted font-bold uppercase tracking-wider">Tên riêng (Names):</span>
            <span v-if="hasDictType('names')" class="badge-status-dict">Đã có</span>
          </div>
          <div class="flex gap-1">
            <input type="text" v-model="editForm.names" class="form-input form-input-sm text-sm flex-1" placeholder="Dịch tên riêng (viết hoa...)">
            <button @click="saveToDictQuick('names')" class="btn btn-sm btn-primary">Lưu</button>
          </div>
        </div>

        <!-- 3. HanViet -->
        <div class="popover-field-group">
          <div class="flex justify-between items-center mb-1">
            <span class="text-[10px] text-muted font-bold uppercase tracking-wider">Phiên âm:</span>
            <span v-if="hasDictType('han_viet')" class="badge-status-dict">Đã có</span>
          </div>
          <div class="flex gap-1">
            <input type="text" v-model="editForm.hanViet" class="form-input form-input-sm text-sm flex-1" placeholder="Phiên âm Hán Việt">
            <button @click="saveToDictQuick('han_viet')" class="btn btn-sm btn-primary">Lưu</button>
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
    <div class="glass-panel p-6 flex flex-col gap-4">
      <div class="mb-1">
        <h3 class="panel-title text-[11px] font-bold tracking-widest uppercase text-secondary">CHỮ TRUNG QUỐC (NGUỒN)</h3>
      </div>
      <textarea
        v-model="chineseText"
        @select="handleTextareaSelect"
        class="form-textarea source-textarea"
        placeholder="Nhập hoặc dán chữ Hán vào đây để dịch. Kéo chuột bôi đen để chọn cụm từ tự do..."
      ></textarea>
    </div>

    <!-- Loading System Status Board -->
    <div v-if="isLoading" class="glass-panel p-4 flex flex-col gap-3 status-board">
      <div class="text-[10px] font-bold uppercase tracking-wider text-muted border-b pb-2 mb-1">Trạng thái hệ thống dịch / Translation System Status</div>
      <div class="flex flex-col gap-2">
        <!-- Item 1: Transcribing Source Format -->
        <div class="flex items-center justify-between text-xs py-1 border-b border-dashed border-color">
          <div class="flex items-center gap-2">
            <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-secondary"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline></svg>
            <span class="font-medium text-secondary">Transcribing source text formatting...</span>
          </div>
          <div class="flex items-center gap-2">
            <div class="w-20 bg-hover h-1">
              <div class="bg-primary h-1" style="width: 100%"></div>
            </div>
            <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" class="text-primary"><polyline points="20 6 9 17 4 12"></polyline></svg>
          </div>
        </div>
        
        <!-- Item 2: Translating -->
        <div class="flex items-center justify-between text-xs py-1 border-b border-dashed border-color">
          <div class="flex items-center gap-2">
            <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-primary"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path></svg>
            <span class="font-bold text-primary">Translating Chinese tokens to VietPhrase...</span>
          </div>
          <div class="flex items-center gap-2">
            <div class="w-20 bg-hover h-1">
              <div class="bg-primary h-1 animate-pulse" style="width: 60%"></div>
            </div>
            <span class="spinner !border-primary"></span>
          </div>
        </div>
        
        <!-- Item 3: Synthesizing -->
        <div class="flex items-center justify-between text-xs py-1">
          <div class="flex items-center gap-2">
            <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-muted"><circle cx="12" cy="12" r="3"></circle><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"></path></svg>
            <span class="font-medium text-muted">Synthesizing Sino-Vietnamese alignment...</span>
          </div>
          <div class="flex items-center gap-2">
            <div class="w-20 bg-hover h-1">
              <div class="bg-primary h-1" style="width: 0%"></div>
            </div>
            <span class="text-[10px] text-muted font-bold tracking-wider uppercase">WAITING</span>
          </div>
        </div>
      </div>
    </div>

    <!-- Middle Row: Interactive 3-Pane translation display -->
    <div v-if="result" class="grid-3 flex-1 min-h-[300px]">
      <!-- 1. Chinese Segment View -->
      <div class="glass-panel p-4 flex flex-col">
        <div class="panel-header-row flex items-center justify-between border-b pb-2 mb-3">
          <h4 class="panel-subtitle text-[12px] font-bold tracking-wider uppercase">Segment Trung Quốc</h4>
          <button @click="copyChinese" class="btn-copy" :class="{ 'copied': copiedState.chinese }" title="Sao chép chữ Hán gốc">
            <svg v-if="!copiedState.chinese" xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="mr-1"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path></svg>
            <svg v-else xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="mr-1"><polyline points="20 6 9 17 4 12"></polyline></svg>
            <span>{{ copiedState.chinese ? 'Đã sao chép' : 'Sao chép' }}</span>
          </button>
        </div>
        <div class="scroll-pane segment-pane font-mono">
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
        <div class="panel-header-row flex items-center justify-between border-b pb-2 mb-3">
          <h4 class="panel-subtitle text-[12px] font-bold tracking-wider uppercase">VietPhrase</h4>
          <button @click="copyVietphrase" class="btn-copy" :class="{ 'copied': copiedState.vietphrase }" title="Sao chép VietPhrase">
            <svg v-if="!copiedState.vietphrase" xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="mr-1"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path></svg>
            <svg v-else xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="mr-1"><polyline points="20 6 9 17 4 12"></polyline></svg>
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
        <div class="panel-header-row flex items-center justify-between border-b pb-2 mb-3">
          <h4 class="panel-subtitle text-[12px] font-bold tracking-wider uppercase">Hán Việt</h4>
          <button @click="copyHanViet" class="btn-copy" :class="{ 'copied': copiedState.hanViet }" title="Sao chép Hán Việt">
            <svg v-if="!copiedState.hanViet" xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="mr-1"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path></svg>
            <svg v-else xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="mr-1"><polyline points="20 6 9 17 4 12"></polyline></svg>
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
          <label class="form-label text-muted mb-1 block text-xs font-bold uppercase tracking-wider">Từ khóa chữ Hán gốc (Có thể sửa đổi tự do để tùy biến):</label>
          <div class="flex gap-2 items-center">
            <input 
              type="text" 
              v-model="editForm.key" 
              class="form-input font-mono text-lg text-accent w-full max-w-md" 
              placeholder="Từ khóa chữ Hán"
              @input="onKeyInput"
            >
            <span v-if="selectedText === 'range'" class="badge-status-dict">Gộp cụm từ</span>
            <span v-else-if="selectedText" class="badge-status-dict">Bôi đen tự do</span>
          </div>
        </div>
        
        <!-- Badges for active dictionary existence -->
        <div class="flex gap-2 self-end mt-2 md:mt-0">
          <span :class="['dict-badge', hasDictType('vietphrase') ? 'active' : 'inactive']">VP</span>
          <span :class="['dict-badge', hasDictType('names') ? 'active' : 'inactive']">Names</span>
          <span :class="['dict-badge', hasDictType('han_viet') ? 'active' : 'inactive']">Phiên Âm</span>
        </div>
      </div>

      <!-- Word Info Table (Structured Key-Value with borders) -->
      <div class="word-info-table-wrapper glass-panel mb-6">
        <table class="word-info-table w-full">
          <tbody>
            <tr>
              <td class="info-label w-1/4">CHỮ HÁN GỐC (ORIGINAL)</td>
              <td class="info-value font-mono font-bold text-accent">{{ editForm.key }}</td>
              <td class="info-label w-1/4">PHIÊN ÂM (PHIENAM)</td>
              <td class="info-value font-bold">{{ summaryInfo.phienam || 'Chưa có' }}</td>
            </tr>
            <tr>
              <td class="info-label">VIETPHRASE ĐẦY ĐỦ (FULL VP)</td>
              <td class="info-value font-bold text-primary">{{ summaryInfo.vietphrase || 'Chưa có' }}</td>
              <td class="info-label">TÊN RIÊNG (NAME)</td>
              <td class="info-value font-bold text-primary">{{ summaryInfo.name || 'Chưa có' }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Dictionary Tooling: 3-column input section for dictionary edits -->
      <div class="grid-3 mb-6">
        <!-- 1. VietPhrase Dict Edit Card -->
        <div class="edit-card">
          <div class="card-header flex justify-between items-center border-b pb-2 mb-3">
            <span class="card-title text-[11px] font-bold uppercase tracking-wider">Từ điển VietPhrase</span>
            <span class="hotkey-tip">HOTKEY: V</span>
          </div>
          <div class="card-body">
            <input type="text" v-model="editForm.vietphrase" class="form-input mb-4" placeholder="Nghĩa dịch VietPhrase">
            <div class="flex gap-2">
              <button @click="saveToDict('vietphrase')" class="btn btn-primary flex-1">LƯU VP</button>
              <button @click="deleteFromDict('vietphrase')" v-if="hasDictType('vietphrase')" class="btn btn-danger btn-outline">XÓA</button>
            </div>
          </div>
        </div>

        <!-- 2. Names Dict Edit Card -->
        <div class="edit-card">
          <div class="card-header flex justify-between items-center border-b pb-2 mb-3">
            <span class="card-title text-[11px] font-bold uppercase tracking-wider">Từ điển Names (Tên riêng)</span>
            <span class="hotkey-tip">HOTKEY: N</span>
          </div>
          <div class="card-body">
            <input type="text" v-model="editForm.names" class="form-input mb-4" placeholder="Nghĩa dịch Names (viết hoa...)">
            <div class="flex gap-2">
              <button @click="saveToDict('names')" class="btn btn-primary flex-1">LƯU NAMES</button>
              <button @click="deleteFromDict('names')" v-if="hasDictType('names')" class="btn btn-danger btn-outline">XÓA</button>
            </div>
          </div>
        </div>

        <!-- 3. HanViet/PhienAm Dict Edit Card -->
        <div class="edit-card">
          <div class="card-header flex justify-between items-center border-b pb-2 mb-3">
            <span class="card-title text-[11px] font-bold uppercase tracking-wider">Từ điển Hán Việt</span>
            <span class="hotkey-tip">HOTKEY: P</span>
          </div>
          <div class="card-body">
            <input type="text" v-model="editForm.hanViet" class="form-input mb-4" placeholder="Phiên âm Hán Việt">
            <div class="flex gap-2">
              <button @click="saveToDict('han_viet')" class="btn btn-primary flex-1">LƯU HÁN VIỆT</button>
              <button @click="deleteFromDict('han_viet')" v-if="hasDictType('han_viet')" class="btn btn-danger btn-outline">XÓA</button>
            </div>
          </div>
        </div>
      </div>

      <!-- Current values display from search matches -->
      <div v-if="dictMatches.length > 0" class="dict-match-list mb-6">
        <h5 class="text-secondary mb-2 text-xs font-bold uppercase tracking-wider">Giá trị hiện tại trong từ điển:</h5>
        <div class="flex flex-wrap gap-2">
          <div v-for="match in dictMatches" :key="match.dict_type" class="dict-match-item py-1 px-3 border border-color">
            <span class="dict-match-type font-bold text-xs text-primary mr-1">[{{ match.dict_type.toUpperCase() }}]:</span>
            <span class="dict-match-val text-xs font-medium">{{ match.value }}</span>
          </div>
        </div>
      </div>

      <!-- External Dictionary Lookup Results (CC-CEDICT & Thiều Chửu) Redesigned -->
      <div v-if="lookupResult" class="external-dict-section mt-6 border-t border-color pt-6">
        <h4 class="section-title mb-4 flex items-center gap-2 text-primary text-[12px] font-bold uppercase tracking-wider">
          <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"></path><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"></path></svg>
          <span>Tra cứu từ điển bổ sung</span>
        </h4>
        
        <!-- Whole Word Definition Card -->
        <div class="whole-word-dict mb-6 glass-panel p-4">
          <h5 class="text-accent mb-3 flex items-center gap-2 border-b border-color pb-2">
            <span class="badge-status-dict">Cả cụm</span>
            <span class="font-mono text-lg font-bold">{{ lookupResult.query }}</span>
          </h5>
          
          <div class="grid-2-cols gap-6">
            <!-- Whole Word CEDICT -->
            <div class="cedict-block">
              <span class="dict-block-header text-[10px] text-muted font-bold uppercase tracking-wider block border-b pb-1 mb-2">CC-CEDICT (MDBG)</span>
              <div v-if="lookupResult.whole_word.cedict && lookupResult.whole_word.cedict.length > 0" class="cedict-entries mt-2">
                <table class="dict-cell-table w-full">
                  <tbody>
                    <tr v-for="(entry, index) in lookupResult.whole_word.cedict" :key="'cedict-w-'+index">
                      <td width="30%" class="font-bold text-primary text-xs font-sans pb-2">
                        {{ entry.pinyin }}
                        <div class="text-[9px] text-muted font-normal mt-0.5">Phồn: {{ entry.traditional }}</div>
                      </td>
                      <td class="text-secondary text-xs pb-2">
                        <div v-for="(m, mi) in entry.meanings" :key="mi" class="mb-1 flex items-start gap-1">
                          <span>•</span>
                          <span>{{ m }}</span>
                        </div>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <div v-else class="text-muted text-xs mt-2 italic">Không tìm thấy cụm từ trong CC-CEDICT.</div>
            </div>
            
            <!-- Whole Word ThieuChuu -->
            <div class="thieuchuu-block">
              <span class="dict-block-header text-[10px] text-muted font-bold uppercase tracking-wider block border-b pb-1 mb-2">Từ điển Thiều Chửu</span>
              <div v-if="lookupResult.whole_word.thieuchuu" class="thieuchuu-entry mt-2">
                <div class="flex items-center gap-2 mb-3 p-1.5 border border-color">
                  <span class="text-primary font-bold text-base">{{ lookupResult.whole_word.thieuchuu.pronunciation }}</span>
                  <span class="text-muted text-xs font-medium">[{{ lookupResult.whole_word.thieuchuu.pinyin }}]</span>
                </div>
                <div class="dict-timeline pl-2 border-l border-color-glow">
                  <div 
                    v-for="(line, li) in formatExplanation(lookupResult.whole_word.thieuchuu.explanation)" 
                    :key="'tc-w-'+li"
                    class="dict-timeline-item"
                  >
                    <div class="dict-index-badge">{{ li + 1 }}</div>
                    <div class="dict-meaning-text text-xs">{{ line }}</div>
                  </div>
                </div>
              </div>
              <div v-else class="text-muted text-xs mt-2 italic">Không tìm thấy cụm từ trong Thiều Chửu.</div>
            </div>
          </div>
        </div>
        
        <!-- Individual Character Definitions Grid -->
        <div v-if="lookupResult.characters && lookupResult.characters.length > 0" class="character-dict">
          <h5 class="text-secondary mb-3 text-xs font-bold uppercase tracking-wider">Chi tiết từng chữ đơn trong cụm từ:</h5>
          <div class="grid-2-cols gap-4">
            <div v-for="c in lookupResult.characters" :key="c.char" class="char-dict-item glass-panel p-4">
              <h6 class="text-accent font-mono text-lg mb-3 border-b border-color pb-1 flex items-center gap-2 justify-between">
                <div class="flex items-center gap-2">
                  <span class="char-circle flex items-center justify-center font-bold text-xs bg-hover border border-color w-6 h-6">{{ c.char }}</span>
                  <span v-if="c.thieuchuu" class="text-primary text-sm font-bold font-sans">{{ c.thieuchuu.pronunciation }}</span>
                </div>
                <span v-if="c.thieuchuu" class="text-muted text-xs font-medium font-sans">[{{ c.thieuchuu.pinyin }}]</span>
              </h6>
              
              <div class="grid-2-cols gap-4">
                <!-- Character CEDICT -->
                <div class="cedict-block">
                  <span class="dict-source-label-sub text-[10px] text-muted font-bold uppercase tracking-wider block border-b pb-1 mb-2">CC-CEDICT</span>
                  <div v-if="c.cedict && c.cedict.length > 0" class="cedict-entries mt-1">
                    <div v-for="(entry, index) in c.cedict" :key="'cedict-c-'+index" class="mb-2 pb-1 border-b border-dashed border-color last:border-0">
                      <div class="text-primary text-xs font-bold mb-1">[{{ entry.pinyin }}]</div>
                      <div v-for="(m, mi) in entry.meanings" :key="mi" class="text-[11px] text-secondary mb-0.5 ml-1 flex items-start gap-1">
                        <span>-</span>
                        <span>{{ m }}</span>
                      </div>
                    </div>
                  </div>
                  <div v-else class="text-muted text-[10px] mt-1 italic">Không có trong CC-CEDICT.</div>
                </div>
                
                <!-- Character ThieuChuu -->
                <div class="thieuchuu-block">
                  <span class="dict-source-label-sub text-[10px] text-muted font-bold uppercase tracking-wider block border-b pb-1 mb-2">Thiều Chửu</span>
                  <div v-if="c.thieuchuu" class="thieuchuu-entry mt-1">
                    <div class="dict-timeline pl-1 border-l border-color">
                      <div 
                        v-for="(line, li) in formatExplanation(c.thieuchuu.explanation).slice(0, 5)" 
                        :key="'tc-c-'+li"
                        class="dict-timeline-item"
                      >
                        <div class="dict-index-badge !w-3.5 !h-3.5 !text-[8px]">{{ li + 1 }}</div>
                        <div class="dict-meaning-text !text-[11px]">{{ line }}</div>
                      </div>
                      <div v-if="formatExplanation(c.thieuchuu.explanation).length > 5" class="text-[10px] text-muted italic mt-1 pl-1">
                        ... và {{ formatExplanation(c.thieuchuu.explanation).length - 5 }} nghĩa khác
                      </div>
                    </div>
                  </div>
                  <div v-else class="text-muted text-[10px] mt-1 italic">Không có trong Thiều Chửu.</div>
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
  color: var(--text-primary);
}

.panel-subtitle {
  font-size: 0.8rem;
  font-weight: 700;
  letter-spacing: 0.05em;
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
  gap: 4px;
  background: #ffffff;
  border: 1px solid var(--border-color);
  color: var(--text-secondary);
  padding: 4px 8px;
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.03em;
  cursor: pointer;
  transition: all var(--transition-fast);
}

.btn-copy:hover {
  background: var(--bg-hover);
  border-color: #181011;
  color: #181011;
}

.btn-copy.copied {
  background: #ffffff;
  border-color: #181011;
  color: #181011;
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
  background: #ffffff;
  min-height: 250px;
}

.word-token {
  transition: all var(--transition-fast);
}

.chinese-word, .vp-word, .hv-word {
  border-bottom: 1px solid var(--border-color);
}

.non-chinese {
  color: var(--text-muted);
  cursor: default;
}

.edit-detail-panel {
  border-left: 2px solid var(--primary);
  animation: slideUp 0.15s cubic-bezier(0.16, 1, 0.3, 1);
}

.dict-badge {
  font-size: 0.65rem;
  font-weight: 700;
  padding: 2px 6px;
  border: 1px solid;
  text-transform: uppercase;
}
.dict-badge.active {
  background: #ffffff;
  color: #181011;
  border-color: #181011;
}
.dict-badge.inactive {
  background: transparent;
  color: var(--text-muted);
  border-color: var(--border-color);
}

.edit-card {
  background: #ffffff;
  border: 1px solid var(--border-color);
  padding: 12px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.card-title {
  color: var(--text-primary);
}

.hotkey-tip {
  font-size: 0.6rem;
  font-weight: 700;
  color: var(--text-muted);
  border: 1px solid var(--border-color);
  padding: 1px 4px;
}

.dict-match-list {
  border-top: 1px solid var(--border-color);
  padding-top: 12px;
  font-size: 0.85rem;
}

.dict-match-item {
  display: flex;
  gap: 4px;
}

.dict-match-type {
  color: var(--primary);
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
  border: 1px solid var(--primary);
  animation: slideUp 0.1s ease-out;
}

.btn-close-popover {
  background: transparent;
  border: none;
  color: var(--text-muted);
  cursor: pointer;
  padding: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.btn-close-popover:hover {
  color: var(--danger);
  background: var(--bg-hover);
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
  background: #ffffff;
  border: 1px solid var(--border-color);
  color: var(--danger);
  padding: 2px 6px;
  cursor: pointer;
  transition: all var(--transition-fast);
}

.btn-delete-quick:hover {
  background: var(--danger);
  color: white;
  border-color: var(--danger);
}

/* Notification Toast */
.notification-toast {
  position: fixed;
  top: 24px;
  right: 24px;
  padding: 10px 20px;
  color: white;
  font-weight: 700;
  font-size: 0.8rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  z-index: 1000;
  animation: slideIn 0.2s ease-out;
}
.toast-success { background: #181011; border: 1px solid #ffffff; }
.toast-warning { background: #7f1d1d; }
.toast-danger { background: #7f1d1d; }

/* Word Info Summary */
.word-info-summary {
  background: #ffffff;
  border: 1px solid var(--border-color);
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
  border-left: 1px solid var(--border-color);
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

.dict-source-label-sub {
  color: var(--primary);
  border-bottom: 1px solid var(--border-color);
}

.char-dict-item {
  border-left: 2px solid var(--primary);
}

.char-circle {
  border-radius: 50% !important;
}

/* Animations */
@keyframes slideUp {
  from { transform: translateY(10px); opacity: 0; }
  to { transform: translateY(0); opacity: 1; }
}

@keyframes slideIn {
  from { transform: translateX(30px); opacity: 0; }
  to { transform: translateX(0); opacity: 1; }
}

.fade-enter-active, .fade-leave-active {
  transition: opacity 0.2s;
}
.fade-enter-from, .fade-leave-to {
  opacity: 0;
}

/* Perfectly round loading spinner */
.spinner {
  width: 14px;
  height: 14px;
  border: 2px solid #eae7e1;
  border-top-color: #ffffff;
  border-radius: 50% !important;
  animation: spin 0.8s linear infinite;
  display: inline-block;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.badge-status-dict {
  font-size: 9px;
  font-weight: 700;
  border: 1px solid var(--border-color);
  color: var(--text-secondary);
  padding: 1px 4px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.btn-outline {
  border-color: var(--border-color);
  background: transparent;
  color: var(--text-secondary);
}
.btn-outline:hover {
  background: var(--bg-hover);
  border-color: #181011;
  color: #181011;
}

.space-separator {
  user-select: none;
}
</style>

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
  color: var(--text-primary);
}

.panel-subtitle {
  font-size: 0.8rem;
  font-weight: 700;
  letter-spacing: 0.05em;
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
  gap: 4px;
  background: #ffffff;
  border: 1px solid var(--border-color);
  color: var(--text-secondary);
  padding: 4px 8px;
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.03em;
  cursor: pointer;
  transition: all var(--transition-fast);
}

.btn-copy:hover {
  background: var(--bg-hover);
  border-color: #181011;
  color: #181011;
}

.btn-copy.copied {
  background: #ffffff;
  border-color: #181011;
  color: #181011;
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
  background: #ffffff;
  min-height: 250px;
}

.word-token {
  transition: all var(--transition-fast);
}

.chinese-word, .vp-word, .hv-word {
  border-bottom: 1px solid var(--border-color);
}

.non-chinese {
  color: var(--text-muted);
  cursor: default;
}

.edit-detail-panel {
  border-left: 2px solid var(--primary);
  animation: slideUp 0.15s cubic-bezier(0.16, 1, 0.3, 1);
}

.dict-badge {
  font-size: 0.65rem;
  font-weight: 700;
  padding: 2px 6px;
  border: 1px solid;
  text-transform: uppercase;
}
.dict-badge.active {
  background: #ffffff;
  color: #181011;
  border-color: #181011;
}
.dict-badge.inactive {
  background: transparent;
  color: var(--text-muted);
  border-color: var(--border-color);
}

.edit-card {
  background: #ffffff;
  border: 1px solid var(--border-color);
  padding: 12px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.card-title {
  color: var(--text-primary);
}

.hotkey-tip {
  font-size: 0.6rem;
  font-weight: 700;
  color: var(--text-muted);
  border: 1px solid var(--border-color);
  padding: 1px 4px;
}

.dict-match-list {
  border-top: 1px solid var(--border-color);
  padding-top: 12px;
  font-size: 0.85rem;
}

.dict-match-item {
  display: flex;
  gap: 4px;
}

.dict-match-type {
  color: var(--primary);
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
  border: 1px solid var(--primary);
  animation: slideUp 0.1s ease-out;
}

.btn-close-popover {
  background: transparent;
  border: none;
  color: var(--text-muted);
  cursor: pointer;
  padding: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.btn-close-popover:hover {
  color: var(--danger);
  background: var(--bg-hover);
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
  background: #ffffff;
  border: 1px solid var(--border-color);
  color: var(--danger);
  padding: 2px 6px;
  cursor: pointer;
  transition: all var(--transition-fast);
}

.btn-delete-quick:hover {
  background: var(--danger);
  color: white;
  border-color: var(--danger);
}

/* Notification Toast */
.notification-toast {
  position: fixed;
  top: 24px;
  right: 24px;
  padding: 10px 20px;
  color: white;
  font-weight: 700;
  font-size: 0.8rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  z-index: 1000;
  animation: slideIn 0.2s ease-out;
}
.toast-success { background: #181011; border: 1px solid #ffffff; }
.toast-warning { background: #7f1d1d; }
.toast-danger { background: #7f1d1d; }

/* Structured Key-Value Word Info Table */
.word-info-table-wrapper {
  background: #ffffff;
  border: 1px solid var(--border-color);
}
.word-info-table {
  border-collapse: collapse;
  width: 100%;
}
.word-info-table td {
  border: 1px solid var(--border-color);
  padding: 10px 14px;
  font-size: 0.85rem;
  vertical-align: middle;
}
.word-info-table .info-label {
  background: var(--bg-hover);
  color: var(--text-secondary);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.05em;
  text-transform: uppercase;
}
.word-info-table .info-value {
  background: #ffffff;
  color: var(--text-primary);
}

/* System status board */
.status-board {
  background: #ffffff;
  border: 1px solid var(--border-color);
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

.dict-source-label-sub {
  color: var(--primary);
  border-bottom: 1px solid var(--border-color);
}

.char-dict-item {
  border-left: 2px solid var(--primary);
}

.char-circle {
  border-radius: 50% !important;
}

/* Animations */
@keyframes slideUp {
  from { transform: translateY(10px); opacity: 0; }
  to { transform: translateY(0); opacity: 1; }
}

@keyframes slideIn {
  from { transform: translateX(30px); opacity: 0; }
  to { transform: translateX(0); opacity: 1; }
}

.fade-enter-active, .fade-leave-active {
  transition: opacity 0.2s;
}
.fade-enter-from, .fade-leave-to {
  opacity: 0;
}

/* Perfectly round loading spinner */
.spinner {
  width: 14px;
  height: 14px;
  border: 2px solid #eae7e1;
  border-top-color: #181011;
  border-radius: 50% !important;
  animation: spin 0.8s linear infinite;
  display: inline-block;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.badge-status-dict {
  font-size: 9px;
  font-weight: 700;
  border: 1px solid var(--border-color);
  color: var(--text-secondary);
  padding: 1px 4px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.btn-outline {
  border-color: var(--border-color);
  background: transparent;
  color: var(--text-secondary);
}
.btn-outline:hover {
  background: var(--bg-hover);
  border-color: #181011;
  color: #181011;
}

.space-separator {
  user-select: none;
}
</style>

