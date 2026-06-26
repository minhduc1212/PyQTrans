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
      <h3 class="panel-title mb-6">Cài đặt Dịch Thuật</h3>

      <div class="settings-grid">
        <!-- 1. Translation Mode -->
        <div class="setting-item">
          <label class="setting-label">Chế độ dịch chính (Translation Mode)</label>
          <div class="radio-group">
            <label class="radio-label">
              <input 
                type="radio" 
                :checked="settings.mode === 'vietphrase_one'" 
                @change="updateVal('mode', 'vietphrase_one')"
              >
              <div class="radio-custom">
                <span class="title">VietPhrase Đơn Nghĩa</span>
                <span class="desc">Chỉ lấy nghĩa đầu tiên của từ điển (Dễ đọc nhất)</span>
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
                <span class="desc">Hiển thị mọi nghĩa cách nhau bằng dấu gạch chéo "/"</span>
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
                <span class="desc">Chuyển từng chữ Hán sang phiên âm Hán Việt thuần túy</span>
              </div>
            </label>
          </div>
        </div>

        <!-- 2. Wrap bracket -->
        <div class="setting-item">
          <label class="setting-label">Bao bọc dấu ngoặc vuông []</label>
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
              <span class="desc">Tiện theo dõi các từ có nhiều nghĩa trong bản dịch VietPhrase đa nghĩa</span>
            </div>
          </div>
        </div>

        <!-- 3. Translation Algorithm -->
        <div class="setting-item">
          <label class="setting-label">Thuật toán phân tích (Algorithm)</label>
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
          <p class="setting-helper mt-2">
            Thuật toán SMART sẽ đánh giá ngữ cảnh xung quanh để tránh việc cắt cụm từ dài hơn ở các chữ tiếp theo.
          </p>
        </div>

        <!-- 4. Prioritize Names -->
        <div class="setting-item">
          <label class="setting-label">Ưu tiên từ điển Names (Tên riêng)</label>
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
              <span class="desc">Ưu tiên tra cứu từ điển Names.txt trước rồi mới tra cứu từ điển VietPhrase</span>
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
  font-size: 1.25rem;
  font-weight: 600;
  border-bottom: 1px solid var(--border-color);
  padding-bottom: 12px;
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
  font-size: 0.95rem;
  font-weight: 600;
  color: var(--text-secondary);
}

.setting-helper {
  font-size: 0.8rem;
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
  background: rgba(255, 255, 255, 0.02);
  border: 1px solid var(--border-color);
  border-radius: 8px;
  padding: 12px 16px;
  cursor: pointer;
  transition: all var(--transition-fast);
}
.radio-label:hover {
  background: var(--bg-hover);
  border-color: var(--border-color-glow);
}

.radio-label input[type="radio"] {
  margin-top: 4px;
  accent-color: var(--primary);
}

.radio-custom {
  display: flex;
  flex-direction: column;
}

.radio-custom .title {
  font-size: 0.95rem;
  font-weight: 600;
  color: var(--text-primary);
}

.radio-custom .desc {
  font-size: 0.8rem;
  color: var(--text-secondary);
}

/* Toggle Switches */
.toggle-container {
  display: flex;
  align-items: center;
  gap: 16px;
  background: rgba(255, 255, 255, 0.01);
  padding: 12px 16px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
}

.toggle-info {
  display: flex;
  flex-direction: column;
}

.toggle-info .title {
  font-size: 0.95rem;
  font-weight: 600;
}

.toggle-info .desc {
  font-size: 0.8rem;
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
  background-color: rgba(255, 255, 255, 0.1);
  transition: .2s;
  border-radius: 24px;
}

.toggle-slider:before {
  position: absolute;
  content: "";
  height: 18px;
  width: 18px;
  left: 3px;
  bottom: 3px;
  background-color: white;
  transition: .2s;
  border-radius: 50%;
}

input:checked + .toggle-slider {
  background-color: var(--primary);
}

input:checked + .toggle-slider:before {
  transform: translateX(20px);
}
</style>
