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
    <!-- Compact Editorial Header -->
    <header class="app-header glass-panel m-4 py-2 px-4">
      <div class="header-main flex items-center justify-between flex-wrap gap-4">
        <!-- Left Side: Logo and Navigation Links in a single row -->
        <div class="flex items-center gap-6">
          <div class="logo-area">
            <h1 class="logo-title">PYQTRANS</h1>
          </div>
          <!-- Navigation Tabs inline next to logo -->
          <nav class="header-nav">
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

        <!-- Right Side: Metrics and translate button -->
        <div class="flex items-center gap-4">
          <!-- Dictionary Statistics compact layout with dividers -->
          <div class="stats-panel flex items-center gap-2 text-xs">
            <span class="stat-lbl">VietPhrase:</span>
            <span class="stat-num mr-2">{{ stats.vietphrase.toLocaleString() }}</span>
            <span class="stat-divider">|</span>
            <span class="stat-lbl ml-2">Names:</span>
            <span class="stat-num mr-2">{{ stats.names.toLocaleString() }}</span>
            <span class="stat-divider">|</span>
            <span class="stat-lbl ml-2">Hán Việt:</span>
            <span class="stat-num mr-2">{{ stats.hanViet.toLocaleString() }}</span>
            <span class="stat-divider">|</span>
            <span class="stat-lbl ml-2">Luật Nhân:</span>
            <span class="stat-num">{{ stats.luatNhan.toLocaleString() }}</span>
          </div>

          <!-- DỊCH VĂN BẢN Button in Header -->
          <button 
            v-if="activeTab === 'translate'"
            @click="triggerTranslate"
            :disabled="tabRef?.isLoading || !tabRef?.canTranslate"
            class="btn btn-primary btn-translate-header"
          >
            <span v-if="tabRef?.isLoading" class="spinner mr-1 !border-white"></span>
            <span>DỊCH VĂN BẢN</span>
          </button>
        </div>
      </div>
    </header>

    <!-- Main Workspace Area -->
    <main class="app-main flex-1 px-4 pb-6">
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
/* Page Layout */
.app-header {
  background: var(--bg-dark);
  border: 1px solid var(--border-color);
}

.px-4 { padding-left: 16px; padding-right: 16px; }
.pb-6 { padding-bottom: 24px; }

/* Logo Branding */
.logo-title {
  font-family: var(--font-sans);
  font-size: 1.1rem;
  font-weight: 800;
  color: #181011;
  letter-spacing: 0.05em;
  display: flex;
  align-items: center;
  gap: 6px;
}

.logo-ver {
  font-size: 0.65rem;
  font-weight: 700;
  border: 1px solid #181011;
  color: #181011;
  padding: 1px 3px;
}

/* Statistics - Compact Editorial Dividers */
.stat-lbl {
  color: var(--text-secondary);
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.stat-num {
  font-family: var(--font-mono);
  font-weight: 700;
  color: #181011;
}

.stat-divider {
  color: var(--border-color);
}

/* Navigation Links */
.header-nav {
  display: flex;
  gap: 4px;
}

.nav-link {
  background: transparent;
  border: 1px solid transparent;
  font-family: var(--font-sans);
  color: var(--text-secondary);
  font-size: 0.8rem;
  font-weight: 700;
  padding: 4px 10px;
  cursor: pointer;
  transition: all var(--transition-fast);
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.nav-link:hover {
  color: var(--text-primary);
  background: var(--bg-hover);
}

.nav-link.active {
  color: #ffffff;
  background: #181011;
  border-color: #181011;
}

/* Compact button in header */
.btn-translate-header {
  padding: 4px 10px;
  font-size: 0.75rem;
  font-weight: 800;
}
</style>
