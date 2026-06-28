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
        <h3 class="panel-title">Quản lý Từ Điển</h3>
        <button @click="triggerAdd" class="btn btn-success">
          <span>+ Thêm Từ Mới</span>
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
        <h4 class="form-title mb-4">
          {{ isEditing ? 'Chỉnh sửa từ' : 'Thêm từ mới vào' }} từ điển
          <span class="highlight-type">{{ dictTypes.find(t => t.value === selectedType)?.label }}</span>
        </h4>
        <div class="form-grid">
          <div class="form-group">
            <label class="form-label">Chữ Hán gốc (Key):</label>
            <input 
              type="text" 
              v-model="form.key" 
              :disabled="isEditing" 
              class="form-input" 
              placeholder="Ví dụ: 教学楼"
            >
          </div>
          <div class="form-group">
            <label class="form-label">Nghĩa dịch (Value):</label>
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
          <button @click="saveEntry" class="btn btn-success">Lưu Lại</button>
        </div>
      </div>
    </Transition>

    <!-- Table of Results -->
    <div class="glass-panel p-4 flex-1 flex flex-col table-container">
      <div v-if="isLoading" class="loader-overlay">
        <span class="spinner"></span>
        <span class="mt-2 text-muted">Đang tải dữ liệu...</span>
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
                    <svg xmlns="http://www.w3.org/2000/svg" class="w-4 h-4 text-primary" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                    </svg>
                  </button>
                  <button @click="deleteEntry(item)" class="btn-icon btn-delete" title="Xóa">
                    <svg xmlns="http://www.w3.org/2000/svg" class="w-4 h-4 text-danger" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                    </svg>
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
        
        <div v-else class="empty-state text-muted">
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
  font-size: 1.15rem;
  font-weight: 600;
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
  border-left: 4px solid var(--secondary);
  animation: slideDown 0.3s cubic-bezier(0.16, 1, 0.3, 1);
}

.form-title {
  font-size: 1rem;
  font-weight: 600;
}

.highlight-type {
  color: var(--secondary);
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

.form-label {
  font-size: 0.85rem;
  font-weight: 600;
  color: var(--text-secondary);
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
  font-size: 0.85rem;
  font-weight: 600;
  color: var(--text-secondary);
  border-bottom: 1px solid var(--border-color);
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.dict-table td {
  padding: 12px;
  font-size: 0.95rem;
  border-bottom: 1px solid var(--border-color);
  color: var(--text-primary);
}

.dict-table tr:hover td {
  background: var(--bg-hover);
}

.key-cell {
  font-weight: 600;
  color: var(--accent);
}

.value-cell {
  word-break: break-all;
}

.btn-icon {
  background: transparent;
  border: none;
  cursor: pointer;
  padding: 6px;
  border-radius: 4px;
  transition: all var(--transition-fast);
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
.btn-icon:hover {
  background: rgba(255, 255, 255, 0.08);
  transform: scale(1.1);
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
  padding: 12px 24px;
  border-radius: 8px;
  color: white;
  font-weight: 500;
  z-index: 100;
  box-shadow: 0 10px 15px -3px rgba(0,0,0,0.3);
}
.toast-success { background: var(--secondary); }
.toast-warning { background: var(--warning); color: #000; }
.toast-danger { background: var(--danger); }

.spinner {
  width: 20px;
  height: 20px;
  border: 2.5px solid rgba(255, 255, 255, 0.3);
  border-top-color: white;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
  display: inline-block;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

/* Animations */
.slide-down-enter-active, .slide-down-leave-active {
  transition: max-height 0.3s ease-in-out, opacity 0.3s;
}
.slide-down-enter-from, .slide-down-leave-to {
  max-height: 0;
  opacity: 0;
  overflow: hidden;
}
</style>
