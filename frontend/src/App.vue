<script setup>
import { ref, reactive, onMounted } from 'vue';
import api from './services/api';
import TranslateTab from './components/TranslateTab.vue';
import DictManagerTab from './components/DictManagerTab.vue';
import SettingsTab from './components/SettingsTab.vue';

// Tab selection: 'translate', 'dict', 'settings'
const activeTab = ref('translate');

// Global translator settings (loaded from localStorage or defaulted)
const settings = reactive({
  mode: 'vietphrase_one',
  wrap: 'none',
  algorithm: 'smart',
  prioritizeNames: true
});

// Dictionary statistics
const stats = reactive({
  names: 0,
  vietphrase: 0,
  hanViet: 0,
  luatNhan: 0
});

// Save settings to local storage
const saveSettings = (newSettings) => {
  Object.assign(settings, newSettings);
  localStorage.setItem('pyqtrans_settings', JSON.stringify(settings));
};

// Ref to active tab component
const tabRef = ref(null);

const triggerTranslate = () => {
  if (tabRef.value && tabRef.value.translateText) {
    tabRef.value.translateText();
  }
};

// Fetch dictionary statistics
const fetchStats = async () => {
  try {
    const data = await api.getStats();
    stats.names = data.names_count;
    stats.vietphrase = data.vietphrase_count;
    stats.hanViet = data.han_viet_count;
    stats.luatNhan = data.luat_nhan_count;
  } catch (error) {
    console.error('Failed to fetch dictionary stats:', error);
  }
};

onMounted(() => {
  // Force Light mode always
  document.body.classList.add('theme-light');
  fetchStats();
});
</script>

<template>
  <div class="app-container">
    <!-- Refined Minimalist Business Header Bar -->
    <header class="app-header glass-panel">
      <div class="header-main flex items-center justify-between flex-wrap gap-4">
        
        <!-- Left Side: Brand and Menu Navigation -->
        <div class="flex items-center gap-8">
          <div class="logo-area">
            <h1 class="logo-title">PYQTRANS</h1>
          </div>
          
          <!-- Navigation Tabs inline after brand -->
          <nav class="header-nav flex items-center">
            <button 
              @click="activeTab = 'translate'" 
              :class="['nav-link', { 'active': activeTab === 'translate' }]"
            >
              Dịch thuật
            </button>
            <button 
              @click="activeTab = 'dict'" 
              :class="['nav-link', { 'active': activeTab === 'dict' }]"
            >
              Quản lý từ điển
            </button>
            <button 
              @click="activeTab = 'settings'" 
              :class="['nav-link', { 'active': activeTab === 'settings' }]"
            >
              Cài đặt dịch
            </button>
          </nav>
        </div>

        <!-- Right Side: Metric content and CTA button -->
        <div class="flex items-center gap-6">
          <div class="stats-panel flex items-center gap-4 text-[11px] font-bold tracking-wider">
            <div class="metric-pair">
              <span class="stat-lbl">VIETPHRASE:</span>
              <span class="stat-num">{{ stats.vietphrase.toLocaleString() }}</span>
            </div>
            <span class="stat-divider">|</span>
            <div class="metric-pair">
              <span class="stat-lbl">NAMES:</span>
              <span class="stat-num">{{ stats.names.toLocaleString() }}</span>
            </div>
            <span class="stat-divider">|</span>
            <div class="metric-pair">
              <span class="stat-lbl">HÁN VIỆT:</span>
              <span class="stat-num">{{ stats.hanViet.toLocaleString() }}</span>
            </div>
            <span class="stat-divider">|</span>
            <div class="metric-pair">
              <span class="stat-lbl">LUẬT NHÂN:</span>
              <span class="stat-num">{{ stats.luatNhan.toLocaleString() }}</span>
            </div>
          </div>

          <!-- Solid monochrome translate button -->
          <button 
            @click="triggerTranslate"
            :disabled="activeTab !== 'translate' || tabRef?.isLoading || !tabRef?.canTranslate"
            class="btn btn-primary btn-translate-header"
            :style="{ visibility: activeTab === 'translate' ? 'visible' : 'hidden' }"
          >
            <span v-if="tabRef?.isLoading" class="spinner mr-1 !border-white"></span>
            <span>DỊCH VĂN BẢN</span>
          </button>
        </div>

      </div>
    </header>

    <!-- Main Centered Body Workspace -->
    <main class="app-main">
      <KeepAlive>
        <component 
          ref="tabRef"
          :is="activeTab === 'translate' ? TranslateTab : activeTab === 'dict' ? DictManagerTab : SettingsTab"
          :settings="settings"
          @update-settings="saveSettings"
          @update-stats="fetchStats"
        />
      </KeepAlive>
    </main>
  </div>
</template>

<style>
/* Centered grid container alignment */
.app-container {
  max-width: 1400px;
  margin: 0 auto;
  padding: 0 32px;
  display: flex;
  flex-direction: column;
  min-height: 100vh;
}

.app-header {
  background: var(--bg-dark);
  border: 1px solid var(--border-color);
  padding: 16px 24px;
  margin: 24px 0 40px 0; /* Significant vertical margin below header line */
}

.app-main {
  padding: 0 0 40px 0;
  flex: 1;
}

/* Logo Brand Styling */
.logo-title {
  font-family: var(--font-sans);
  font-size: 1.15rem;
  font-weight: 800;
  color: #181011;
  letter-spacing: 0.1em;
}

/* Navigation Links */
.header-nav {
  display: flex;
  gap: 16px;
}

.nav-link {
  background: transparent;
  border: none;
  font-family: var(--font-sans);
  color: var(--text-secondary);
  font-size: 0.85rem;
  font-weight: 700;
  padding: 6px 12px;
  cursor: pointer;
  transition: all var(--transition-fast);
  text-transform: uppercase;
  letter-spacing: 0.05em;
  border-bottom: 2px solid transparent;
  white-space: nowrap;
}

.nav-link:hover {
  color: var(--text-primary);
}

.nav-link.active {
  color: #181011;
  border-bottom: 2px solid #181011; /* Clean highlighted line in the middle */
}

/* Statistics metrics */
.stat-lbl {
  color: var(--text-secondary);
}

.stat-num {
  font-family: var(--font-mono);
  color: #181011;
  margin-left: 4px;
}

.stat-divider {
  color: var(--border-color);
  user-select: none;
}

/* Header Action Button */
.btn-translate-header {
  padding: 8px 16px;
  font-size: 0.75rem;
  font-weight: 800;
  letter-spacing: 0.05em;
}
</style>
