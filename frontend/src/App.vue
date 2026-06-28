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

const currentTheme = ref('dark');

const toggleTheme = () => {
  const body = document.body;
  if (body.classList.contains('theme-light')) {
    body.classList.remove('theme-light');
    currentTheme.value = 'dark';
    localStorage.setItem('pyqtrans_theme', 'dark');
  } else {
    body.classList.add('theme-light');
    currentTheme.value = 'light';
    localStorage.setItem('pyqtrans_theme', 'light');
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
  // Load saved settings
  const saved = localStorage.getItem('pyqtrans_settings');
  if (saved) {
    try {
      const parsed = JSON.parse(saved);
      Object.assign(settings, parsed);
    } catch (e) {
      console.error('Failed to parse settings:', e);
    }
  }

  // Load saved theme
  const savedTheme = localStorage.getItem('pyqtrans_theme') || 'dark';
  if (savedTheme === 'light') {
    document.body.classList.add('theme-light');
    currentTheme.value = 'light';
  } else {
    document.body.classList.remove('theme-light');
    currentTheme.value = 'dark';
  }

  fetchStats();
});
</script>

<template>
  <div class="app-container">
    <!-- Beautiful Premium Header -->
    <header class="app-header glass-panel m-4 p-4">
      <div class="header-main flex items-center justify-between">
        <div class="logo-area">
          <div class="flex items-center gap-3">
            <h1 class="logo-title">PyQTrans <span class="logo-ver">Web 2.0</span></h1>
            <button @click="toggleTheme" class="btn btn-secondary py-1 px-3 text-xs" style="text-transform: none;">
              <span v-if="currentTheme === 'light'">🌙 Tối</span>
              <span v-else>☀️ Sáng</span>
            </button>
          </div>
          <p class="logo-sub">Trình dịch Trung - Việt thông minh & hiện đại</p>
        </div>

        <!-- Dictionary Statistics Badges -->
        <div class="stats-panel flex gap-4">
          <div class="stat-box">
            <span class="stat-num">{{ stats.vietphrase.toLocaleString() }}</span>
            <span class="stat-lbl">VietPhrase</span>
          </div>
          <div class="stat-box">
            <span class="stat-num">{{ stats.names.toLocaleString() }}</span>
            <span class="stat-lbl">Names</span>
          </div>
          <div class="stat-box">
            <span class="stat-num">{{ stats.hanViet.toLocaleString() }}</span>
            <span class="stat-lbl">Hán Việt</span>
          </div>
          <div class="stat-box">
            <span class="stat-num">{{ stats.luatNhan.toLocaleString() }}</span>
            <span class="stat-lbl">Luật Nhân</span>
          </div>
        </div>
      </div>

      <!-- Navigation Tabs -->
      <nav class="header-nav mt-4">
        <button 
          @click="activeTab = 'translate'" 
          :class="['nav-link', { 'active': activeTab === 'translate' }]"
        >
          📝 Dịch thuật
        </button>
        <button 
          @click="activeTab = 'dict'" 
          :class="['nav-link', { 'active': activeTab === 'dict' }]"
        >
          📂 Quản lý từ điển
        </button>
        <button 
          @click="activeTab = 'settings'" 
          :class="['nav-link', { 'active': activeTab === 'settings' }]"
        >
          ⚙️ Cài đặt dịch
        </button>
      </nav>
    </header>

    <!-- Main Workspace Area -->
    <main class="app-main flex-1 px-4 pb-6">
      <KeepAlive>
        <component 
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
  border-radius: 16px;
  background: linear-gradient(135deg, rgba(30, 37, 65, 0.6) 0%, rgba(18, 22, 38, 0.7) 100%);
  border: 1px solid rgba(255, 255, 255, 0.08);
}

.px-4 { padding-left: 16px; padding-right: 16px; }
.pb-6 { padding-bottom: 24px; }

/* Logo Branding */
.logo-title {
  font-size: 1.6rem;
  font-weight: 800;
  background: linear-gradient(to right, #6366f1, #d946ef, #10b981);
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
  display: flex;
  align-items: center;
  gap: 8px;
}

.logo-ver {
  font-size: 0.8rem;
  font-weight: 600;
  background: var(--primary-glow);
  color: var(--primary);
  border: 1px solid var(--border-color-glow);
  padding: 1px 6px;
  border-radius: 6px;
  -webkit-text-fill-color: initial; /* Reset text gradient */
}

.logo-sub {
  font-size: 0.85rem;
  color: var(--text-secondary);
}

/* Statistics widgets */
.stat-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  background: rgba(0, 0, 0, 0.2);
  border: 1px solid var(--border-color);
  padding: 6px 16px;
  border-radius: 10px;
  min-width: 90px;
}

.stat-num {
  font-family: var(--font-mono);
  font-size: 1.1rem;
  font-weight: 700;
  color: var(--secondary);
}

.stat-lbl {
  font-size: 0.7rem;
  color: var(--text-secondary);
  font-weight: 500;
  text-transform: uppercase;
}

/* Navigation Links */
.header-nav {
  display: flex;
  gap: 12px;
  border-top: 1px solid var(--border-color);
  padding-top: 16px;
}

.nav-link {
  background: transparent;
  border: none;
  font-family: var(--font-sans);
  color: var(--text-secondary);
  font-size: 0.95rem;
  font-weight: 600;
  padding: 8px 16px;
  border-radius: 8px;
  cursor: pointer;
  transition: all var(--transition-fast);
}

.nav-link:hover {
  color: var(--text-primary);
  background: var(--bg-hover);
}

.nav-link.active {
  color: white;
  background: var(--primary);
  box-shadow: 0 4px 12px var(--primary-glow);
}
</style>
