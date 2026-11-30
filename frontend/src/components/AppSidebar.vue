<template>
  <aside class="sidebar" :style="{ width: width + 'px', minWidth: width + 'px' }">
    <div class="brand">
      <div class="brand-icon">
        <img src="../assets/logo.jpg" width="28" height="28" alt=""
             style="display:block; aspect-ratio:1;">
      </div>
      <div>
        <div class="brand-title">РВК Справочник</div>
        <div class="brand-sub">Телефонный справочник</div>
      </div>
    </div>

    <div class="search-wrap">
      <svg viewBox="0 0 24 24" width="16" height="16" class="search-icon">
        <path
          d="M11 4a7 7 0 1 0 4.9 12L21 21M11 4a7 7 0 1 1 0 14 7 7 0 0 1 0-14z"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
          stroke-linecap="round"
        />
      </svg>
      <input
        ref="searchInput"
        type="search"
        v-model="query"
        placeholder="Поиск по имени, логину, телефону..."
        @input="onSearchInput"
      />
      <kbd class="search-kbd" title="Быстрый фокус на поиск">Ctrl K</kbd>
    </div>

    <DepartmentTree />

    <div class="sidebar-footer">
      <button
        v-if="!auth.isAuthenticated"
        class="admin-login-btn"
        title="Войти под администратором"
        @click="router.push({ name: 'login', query: { redirect: route.fullPath } })"
      >
        Войти как администратор
      </button>

      <div v-if="auth.isAuthenticated" class="user-block">
        <div class="user-avatar">{{ userInitials }}</div>
        <div class="user-info">
          <div class="user-name">{{ auth.user?.username || '—' }}</div>
          <div class="user-role">{{ roleLabel }}</div>
        </div>
      </div>

      <button
        v-if="auth.isAdmin"
        class="import-btn"
        :class="{ loading: importing }"
        :disabled="importing"
        title="Импортировать из AD"
        @click="runImport"
      >
        ⟳
      </button>

      <RouterLink
        v-if="auth.isAdmin"
        :to="{ name: 'manual' }"
        class="import-btn"
        title="Ручные записи"
      >
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor"
             stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/>
          <circle cx="9" cy="7" r="4"/>
          <line x1="19" y1="8" x2="19" y2="14"/>
          <line x1="22" y1="11" x2="16" y2="11"/>
        </svg>
      </RouterLink>

      <RouterLink
        v-if="auth.isSuperadmin"
        :to="{ name: 'admins' }"
        class="import-btn"
        title="Администраторы"
      >
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor"
             stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/>
          <circle cx="9" cy="7" r="4"/>
          <path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>
        </svg>
      </RouterLink>

      <button v-if="auth.isAuthenticated" class="logout-btn" title="Выйти" @click="onLogout">⏻</button>
    </div>

    <div
      class="sidebar-resize"
      title="Потяните, чтобы изменить ширину"
      @mousedown.prevent="startResize"
      @dblclick="resetWidth"
    ></div>
  </aside>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { apiPost } from '../api'
import { useToast } from '../composables/useToast'
import DepartmentTree from './DepartmentTree.vue'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const toast = useToast()

const query = ref('')
const searchInput = ref(null)
const importing = ref(false)

function onGlobalKeydown(e) {
  const typing = ['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName)
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault()
    searchInput.value?.focus()
    searchInput.value?.select()
  } else if (!typing && e.key === '/') {
    e.preventDefault()
    searchInput.value?.focus()
  }
}
onMounted(() => window.addEventListener('keydown', onGlobalKeydown))
onUnmounted(() => window.removeEventListener('keydown', onGlobalKeydown))

const WIDTH_KEY = 'phonebook.sidebar-width'
const DEFAULT_WIDTH = 600
const width = ref(
  Math.min(600, Math.max(220, Number(localStorage.getItem(WIDTH_KEY)) || DEFAULT_WIDTH))
)

function startResize(e) {
  const startX = e.clientX
  const startWidth = width.value
  const onMove = (ev) => {
    width.value = Math.min(600, Math.max(220, startWidth + ev.clientX - startX))
  }
  const onUp = () => {
    document.removeEventListener('mousemove', onMove)
    document.removeEventListener('mouseup', onUp)
    document.body.style.cursor = ''
    document.body.style.userSelect = ''
    localStorage.setItem(WIDTH_KEY, String(width.value))
  }
  document.addEventListener('mousemove', onMove)
  document.addEventListener('mouseup', onUp)
  document.body.style.cursor = 'col-resize'
  document.body.style.userSelect = 'none'
}

function resetWidth() {
  width.value = DEFAULT_WIDTH
  localStorage.removeItem(WIDTH_KEY)
}

watch(
  () => (route.name === 'search' ? String(route.query.q || '') : null),
  (q) => {
    if (q !== null && q.trim() !== query.value.trim()) query.value = q
  },
  { immediate: true }
)

const roleLabel = computed(() => {
  if (auth.isSuperadmin) return 'Главный администратор'
  return auth.isAdmin ? 'Администратор' : 'Сотрудник'
})

const userInitials = computed(() => (auth.user?.username || '?').slice(0, 2).toUpperCase())

let debounceTimer = null
function onSearchInput() {
  clearTimeout(debounceTimer)
  const q = query.value.trim()
  if (!q) {
    if (route.name === 'search') router.push({ name: 'welcome' })
    return
  }
  debounceTimer = setTimeout(() => router.push({ name: 'search', query: { q } }), 250)
}

async function runImport() {
  if (!confirm('Запустить синхронизацию с AD? Номера, внесённые вручную, сохранятся.')) return
  importing.value = true
  try {
    const res = await apiPost('/api/admin/import')
    toast.success(`Импорт завершён: ${res.departments} отделов, ${res.employees} сотрудников`)
    window.dispatchEvent(new Event('tree:reload'))
  } catch (e) {
    toast.error(e.message)
  } finally {
    importing.value = false
  }
}

function onLogout() {
  auth.logout()
  router.push({ name: 'login' })
}
</script>