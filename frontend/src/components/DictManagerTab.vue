<script setup>
import { ref, reactive, onMounted, watch } from 'vue';
import api from '../services/api';

const emit = defineEmits(['update-stats']);

const dictTypes = [
  { value: 'vietphrase', label: 'VietPhrase' },
  { value: 'names', label: 'Names (Tên riêng)' },
  { value: 'han_viet', label: 'Phiên âm Hán Việt' },
  { value: 'luat_nhan', label: 'Luật Nhân' }
];

const selectedType = ref('vietphrase');
const searchQuery = ref('');
const results = ref([]);
const isLoading = ref(false);

// Form for Adding / Editing
const showForm = ref(false);
const isEditing = ref(false);
const form = reactive({
  key: '',
  value: ''
});

// Toast Notifications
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

// Search dictionary
const doSearch = async () => {
  isLoading.value = true;
  try {
    const data = await api.searchDict(searchQuery.value, selectedType.value, 150);
    results.value = data;
  } catch (error) {
    showNotification('Lỗi khi tải dữ liệu: ' + (error.response?.data?.detail || error.message), 'danger');
  } finally {
    isLoading.value = false;
  }
};

// Trigger search when dictionary type changes
watch(selectedType, () => {
  doSearch();
});

// Add new entry trigger
const triggerAdd = () => {
  isEditing.value = false;
  form.key = '';
  form.value = '';
  showForm.value = true;
};

// Edit entry trigger
const triggerEdit = (item) => {
  isEditing.value = true;
  form.key = item.key;
  form.value = item.value;
  showForm.value = true;
};

// Save entry
const saveEntry = async () => {
  const key = form.key.trim();
  const val = form.value.trim();
  
  if (!key || !val) {
    showNotification('Vui lòng nhập đầy đủ Từ khóa và Nghĩa dịch!', 'warning');
    return;
  }
  
  try {
    await api.updateEntry(selectedType.value, key, val);
    showNotification(isEditing.value ? 'Cập nhật thành công!' : 'Thêm mới thành công!', 'success');
    showForm.value = false;
    doSearch();
    emit('update-stats');
  } catch (error) {
    showNotification('Lỗi khi lưu: ' + (error.response?.data?.detail || error.message), 'danger');
  }
};

// Delete entry
const deleteEntry = async (item) => {
  if (!confirm(`Bạn có chắc muốn xóa từ "${item.key}" khỏi từ điển [${selectedType.value}]?`)) return;
  
  try {
    await api.deleteEntry(selectedType.value, item.key);
    showNotification('Đã xóa thành công!', 'success');
    doSearch();
    emit('update-stats');
  } catch (error) {
    showNotification('Lỗi khi xóa: ' + (error.response?.data?.detail || error.message), 'danger');
  }
};

onMounted(() => {
  doSearch();
});
</script>

<template>
  <div class="dict-manager-tab flex flex-col gap-4">
    <!-- Notification Toast -->
    <Transition name="fade">
      <div v-if="notification.show" :class="['notification-toast', `toast-${notification.type}`]">
        {{ notification.message }}
      </div>
    </Transition>

    <!-- Search & Control Header -->
    <div class="glass-panel p-4 flex flex-col gap-4">
      <div class="flex items-center justify-between">
        <h3 class="panel-title text-[12px] font-bold tracking-wider uppercase">Quản lý Từ Điển</h3>
        <button @click="triggerAdd" class="btn btn-primary">
          <span>+ THÊM TỪ MỚI</span>
        </button>
      </div>

      <div class="search-bar-row">
        <!-- Dict Type Selector -->
        <select v-model="selectedType" class="form-select select-dict-type">
          <option v-for="type in dictTypes" :key="type.value" :value="type.value">
            {{ type.label }}
          </option>
        </select>

        <!-- Search Input -->
        <div class="search-input-container">
          <input 
            type="text" 
            v-model="searchQuery" 
            @keyup.enter="doSearch"
            class="form-input" 
            placeholder="Tìm kiếm theo chữ Hán hoặc nghĩa tiếng Việt... (Nhấn Enter)"
          >
          <button @click="doSearch" class="btn btn-primary btn-search">Tìm</button>
        </div>
      </div>
    </div>

    <!-- Inline Add/Edit Form Overlay Panel -->
    <Transition name="slide-down">
      <div v-if="showForm" class="glass-panel p-4 edit-form-panel">
        <h4 class="form-title text-xs font-bold uppercase tracking-wider mb-4">
          {{ isEditing ? 'Chỉnh sửa từ' : 'Thêm từ mới vào' }} từ điển:
          <span class="highlight-type text-accent ml-1">{{ dictTypes.find(t => t.value === selectedType)?.label }}</span>
        </h4>
        <div class="form-grid">
          <div class="form-group">
            <label class="form-label text-[10px] font-bold uppercase tracking-wider text-muted">Chữ Hán gốc (Key):</label>
            <input 
              type="text" 
              v-model="form.key" 
              :disabled="isEditing" 
              class="form-input" 
              placeholder="Ví dụ: 教学楼"
            >
          </div>
          <div class="form-group">
            <label class="form-label text-[10px] font-bold uppercase tracking-wider text-muted">Nghĩa dịch (Value):</label>
            <input 
              type="text" 
              v-model="form.value" 
              class="form-input" 
              placeholder="Ví dụ: lầu dạy học/lớp học"
            >
          </div>
        </div>
        <div class="flex gap-2 justify-end mt-4">
          <button @click="showForm = false" class="btn btn-secondary">Hủy</button>
          <button @click="saveEntry" class="btn btn-primary">Lưu Lại</button>
        </div>
      </div>
    </Transition>

    <!-- Table of Results -->
    <div class="glass-panel p-4 flex-1 flex flex-col table-container">
      <div v-if="isLoading" class="loader-overlay">
        <span class="spinner"></span>
        <span class="mt-2 text-xs font-bold uppercase tracking-wider text-muted">Đang tải dữ liệu...</span>
      </div>

      <div class="table-scroll" v-else>
        <table class="dict-table" v-if="results.length > 0">
          <thead>
            <tr>
              <th width="35%">Chữ Hán (Từ khóa)</th>
              <th width="50%">Nghĩa dịch / Phép biến đổi</th>
              <th width="15%" class="text-center">Thao tác</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in results" :key="item.key">
              <td class="key-cell font-mono">{{ item.key }}</td>
              <td class="value-cell">{{ item.value }}</td>
              <td class="actions-cell text-center">
                <div class="flex gap-2 justify-center">
                  <button @click="triggerEdit(item)" class="btn-icon btn-edit" title="Sửa">
                    <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"></path><path d="M18.5 2.5a2.121 2.121 0 1 1 3 3L12 15l-4 1 1-4z"></path></svg>
                  </button>
                  <button @click="deleteEntry(item)" class="btn-icon btn-delete" title="Xóa">
                    <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path><line x1="10" y1="11" x2="10" y2="17"></line><line x1="14" y1="11" x2="14" y2="17"></line></svg>
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
        
        <div v-else class="empty-state text-xs font-bold uppercase tracking-wider text-muted">
          <span>Không tìm thấy từ nào phù hợp. Bạn có thể nhấn "+ Thêm Từ Mới" để bắt đầu.</span>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.dict-manager-tab {
  height: 100%;
}

.panel-title {
  color: var(--text-primary);
}

.search-bar-row {
  display: flex;
  gap: 12px;
}

.select-dict-type {
  width: 220px;
}

.search-input-container {
  display: flex;
  flex: 1;
  gap: 8px;
}

.btn-search {
  padding-left: 20px;
  padding-right: 20px;
}

.edit-form-panel {
  border-left: 2px solid var(--primary);
  animation: slideDown 0.15s cubic-bezier(0.16, 1, 0.3, 1);
}

.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

.form-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.table-container {
  position: relative;
  min-height: 400px;
}

.table-scroll {
  flex: 1;
  overflow-y: auto;
  max-height: 600px;
}

.dict-table {
  width: 100%;
  border-collapse: collapse;
  text-align: left;
}

.dict-table th {
  padding: 12px;
  font-size: 11px;
  font-weight: 700;
  color: var(--text-secondary);
  border-bottom: 1px solid var(--border-color);
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.dict-table td {
  padding: 12px;
  font-size: 0.9rem;
  border-bottom: 1px solid var(--border-color);
  color: var(--text-primary);
}

.dict-table tr:hover td {
  background: var(--bg-hover);
}

.key-cell {
  font-weight: 700;
  color: var(--accent);
}

.value-cell {
  word-break: break-all;
}

.btn-icon {
  background: transparent;
  border: 1px solid var(--border-color);
  cursor: pointer;
  padding: 6px;
  transition: all var(--transition-fast);
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
.btn-icon:hover {
  background: var(--bg-hover);
  border-color: #181011;
}

.loader-overlay {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  flex: 1;
}

.empty-state {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 48px;
  text-align: center;
}

.text-center { text-align: center; }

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
  z-index: 100;
}
.toast-success { background: #181011; border: 1px solid #ffffff; }
.toast-warning { background: #7f1d1d; }
.toast-danger { background: #7f1d1d; }

.spinner {
  width: 16px;
  height: 16px;
  border: 2px solid #eae7e1;
  border-top-color: #181011;
  border-radius: 50% !important;
  animation: spin 0.8s linear infinite;
  display: inline-block;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

/* Animations */
.slide-down-enter-active, .slide-down-leave-active {
  transition: max-height 0.2s ease-out, opacity 0.2s;
}
.slide-down-enter-from, .slide-down-leave-to {
  max-height: 0;
  opacity: 0;
  overflow: hidden;
}
</style>
