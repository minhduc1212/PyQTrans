<script setup>
import { ref } from 'vue';

const props = defineProps({
  settings: {
    type: Object,
    required: true
  }
});

const emit = defineEmits(['update-settings']);

const updateVal = (key, val) => {
  const newSettings = { ...props.settings, [key]: val };
  emit('update-settings', newSettings);
};
</script>

<template>
  <div class="settings-tab flex flex-col gap-4">
    <div class="glass-panel p-6">
      <h3 class="panel-title mb-6 text-[12px] font-bold tracking-wider uppercase border-b pb-3">Cài đặt Dịch Thuật</h3>

      <div class="settings-grid">
        <!-- 1. Translation Mode -->
        <div class="setting-item">
          <label class="setting-label text-xs font-bold uppercase tracking-wider text-muted">Chế độ dịch chính (Translation Mode)</label>
          <div class="radio-group">
            <label class="radio-label">
              <input 
                type="radio" 
                :checked="settings.mode === 'vietphrase_one'" 
                @change="updateVal('mode', 'vietphrase_one')"
              >
              <div class="radio-custom">
                <span class="title">VietPhrase Đơn Nghĩa</span>
                <span class="desc text-xs mt-0.5">Chỉ lấy nghĩa đầu tiên của từ điển (Dễ đọc nhất)</span>
              </div>
            </label>
            <label class="radio-label">
              <input 
                type="radio" 
                :checked="settings.mode === 'vietphrase'" 
                @change="updateVal('mode', 'vietphrase')"
              >
              <div class="radio-custom">
                <span class="title">VietPhrase Đa Nghĩa</span>
                <span class="desc text-xs mt-0.5">Hiển thị mọi nghĩa cách nhau bằng dấu gạch chéo "/"</span>
              </div>
            </label>
            <label class="radio-label">
              <input 
                type="radio" 
                :checked="settings.mode === 'han_viet'" 
                @change="updateVal('mode', 'han_viet')"
              >
              <div class="radio-custom">
                <span class="title">Phiên Âm Hán Việt</span>
                <span class="desc text-xs mt-0.5">Chuyển từng chữ Hán sang phiên âm Hán Việt thuần túy</span>
              </div>
            </label>
          </div>
        </div>

        <!-- 2. Wrap bracket -->
        <div class="setting-item">
          <label class="setting-label text-xs font-bold uppercase tracking-wider text-muted">Bao bọc dấu ngoặc vuông []</label>
          <div class="toggle-container">
            <label class="toggle-switch">
              <input 
                type="checkbox" 
                :checked="settings.wrap === 'bracket'" 
                @change="updateVal('wrap', settings.wrap === 'bracket' ? 'none' : 'bracket')"
              >
              <span class="toggle-slider"></span>
            </label>
            <div class="toggle-info">
              <span class="title">Bọc dấu [ ] quanh cụm nhiều nghĩa</span>
              <span class="desc text-xs mt-0.5">Tiện theo dõi các từ có nhiều nghĩa trong bản dịch VietPhrase đa nghĩa</span>
            </div>
          </div>
        </div>

        <!-- 3. Translation Algorithm -->
        <div class="setting-item">
          <label class="setting-label text-xs font-bold uppercase tracking-wider text-muted">Thuật toán phân tích (Algorithm)</label>
          <div class="select-wrapper">
            <select 
              :value="settings.algorithm" 
              @change="updateVal('algorithm', $event.target.value)"
              class="form-select"
            >
              <option value="smart">SMART Algorithm (Khuyên dùng - giống QuickTranslator gốc)</option>
              <option value="longest_match">Longest Match (Tham lam khớp dài nhất trước)</option>
            </select>
          </div>
          <p class="setting-helper mt-2 text-xs">
            Thuật toán SMART sẽ đánh giá ngữ cảnh xung quanh để tránh việc cắt cụm từ dài hơn ở các chữ tiếp theo.
          </p>
        </div>

        <!-- 4. Prioritize Names -->
        <div class="setting-item">
          <label class="setting-label text-xs font-bold uppercase tracking-wider text-muted">Ưu tiên từ điển Names (Tên riêng)</label>
          <div class="toggle-container">
            <label class="toggle-switch">
              <input 
                type="checkbox" 
                :checked="settings.prioritizeNames" 
                @change="updateVal('prioritizeNames', !settings.prioritizeNames)"
              >
              <span class="toggle-slider"></span>
            </label>
            <div class="toggle-info">
              <span class="title">Dịch tên riêng trước</span>
              <span class="desc text-xs mt-0.5">Ưu tiên tra cứu từ điển Names.txt trước rồi mới tra cứu từ điển VietPhrase</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.settings-tab {
  max-width: 800px;
  margin: 0 auto;
}

.panel-title {
  color: var(--text-primary);
}

.settings-grid {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.setting-item {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.setting-label {
  color: var(--text-secondary);
}

.setting-helper {
  color: var(--text-muted);
}

/* Radio Cards */
.radio-group {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.radio-label {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  background: #ffffff;
  border: 1px solid var(--border-color);
  padding: 12px 16px;
  cursor: pointer;
  transition: all var(--transition-fast);
}
.radio-label:hover {
  background: var(--bg-hover);
  border-color: #181011;
}

.radio-label input[type="radio"] {
  margin-top: 4px;
  accent-color: #181011;
}

.radio-custom {
  display: flex;
  flex-direction: column;
}

.radio-custom .title {
  font-size: 0.9rem;
  font-weight: 700;
  color: var(--text-primary);
}

.radio-custom .desc {
  color: var(--text-secondary);
}

/* Toggle Switches */
.toggle-container {
  display: flex;
  align-items: center;
  gap: 16px;
  background: #ffffff;
  padding: 12px 16px;
  border: 1px solid var(--border-color);
}

.toggle-info {
  display: flex;
  flex-direction: column;
}

.toggle-info .title {
  font-size: 0.9rem;
  font-weight: 700;
}

.toggle-info .desc {
  color: var(--text-secondary);
}

.toggle-switch {
  position: relative;
  display: inline-block;
  width: 44px;
  height: 24px;
  flex-shrink: 0;
}

.toggle-switch input {
  opacity: 0;
  width: 0;
  height: 0;
}

.toggle-slider {
  position: absolute;
  cursor: pointer;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background-color: var(--bg-hover);
  border: 1px solid var(--border-color);
  transition: .15s;
}

.toggle-slider:before {
  position: absolute;
  content: "";
  height: 16px;
  width: 16px;
  left: 3px;
  bottom: 3px;
  background-color: #181011;
  transition: .15s;
}

input:checked + .toggle-slider {
  background-color: #181011;
  border-color: #181011;
}

input:checked + .toggle-slider:before {
  transform: translateX(20px);
  background-color: #ffffff;
}
</style>
