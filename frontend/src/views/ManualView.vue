<template>
  <div class="manual">
    <h1 class="manual-title">Ручные записи</h1>
    <p class="manual-hint">
      Сотрудники и отделы, которых нет в Active Directory. Они не будут
      перезаписаны при синхронизации. Если логин сотрудника появится в AD,
      данные из AD станут приоритетными.
    </p>

    <section class="block">
      <h2 class="block-title">Отделы</h2>

      <form class="dept-form" @submit.prevent="saveDepartment">
        <input
          v-model="deptForm.name"
          class="form-input"
          placeholder="Название отдела"
          :disabled="deptSaving"
        />
        <select v-model="deptForm.parent_id" class="form-input form-select" :disabled="deptSaving">
          <option :value="null">Без родителя</option>
          <option v-for="d in departments" :key="d.id" :value="d.id">{{ deptLabel(d) }}</option>
        </select>
        <button type="submit" class="form-btn" :disabled="deptSaving || !deptForm.name.trim()">
          {{ deptEditing ? 'Сохранить' : 'Добавить' }}
        </button>
        <button v-if="deptEditing" type="button" class="form-btn form-btn-ghost" @click="resetDeptForm">
          Отмена
        </button>
      </form>

      <div v-if="!departments.length" class="empty">Отделов пока нет</div>
      <div v-else class="list">
        <div v-for="d in departments" :key="d.id" class="list-row">
          <div class="row-main">
            <span class="row-name">{{ deptLabel(d) }}</span>
            <span v-if="!d.manual" class="row-badge">из AD</span>
          </div>
          <template v-if="d.manual">
            <button class="row-btn" @click="editDepartment(d)">Изменить</button>
            <button class="row-btn row-btn-danger" @click="removeDepartment(d)">Удалить</button>
          </template>
        </div>
      </div>
    </section>

    <section class="block">
      <h2 class="block-title">Сотрудники</h2>

      <form class="emp-form" @submit.prevent="saveEmployee">
        <div class="form-grid">
          <input v-model="empForm.login" class="form-input" placeholder="Логин *" :disabled="empEditing" />
          <input v-model="empForm.full_name" class="form-input" placeholder="ФИО *" />
          <input v-model="empForm.title" class="form-input" placeholder="Должность" />
          <input v-model="empForm.email" class="form-input" placeholder="Email" />
          <select v-model="empForm.department_id" class="form-input form-select">
            <option :value="null">Без отдела</option>
            <option v-for="d in departments" :key="d.id" :value="d.id">{{ deptLabel(d) }}</option>
          </select>
          <input v-model="empForm.phone" class="form-input" placeholder="Рабочий" />
          <input v-model="empForm.mobile" class="form-input" placeholder="Мобильный" />
          <input v-model="empForm.ip_phone" class="form-input" placeholder="IP-телефон" />
          <input v-model="empForm.other_phone" class="form-input" placeholder="Другой" />
          <input v-model="empForm.sip_line" class="form-input" placeholder="SIP/Teams" />
          <input v-model="empForm.office" class="form-input" placeholder="Кабинет" />
          <input v-model="empForm.city" class="form-input" placeholder="Город" />
        </div>
        <div class="form-actions">
          <button type="submit" class="form-btn" :disabled="empSaving || !empForm.login.trim() || !empForm.full_name.trim()">
            {{ empEditing ? 'Сохранить' : 'Добавить' }}
          </button>
          <button v-if="empEditing" type="button" class="form-btn form-btn-ghost" @click="resetEmpForm">
            Отмена
          </button>
        </div>
      </form>

      <div v-if="!employees.length" class="empty">Ручных сотрудников пока нет</div>
      <div v-else class="list">
        <div v-for="e in employees" :key="e.login" class="list-row">
          <div class="row-main">
            <span class="row-name">{{ e.full_name }}</span>
            <span class="row-sub">
              {{ e.login }}<template v-if="e.department_name"> · {{ e.department_name }}</template>
              <template v-if="e.phone"> · {{ e.phone }}</template>
            </span>
          </div>
          <RouterLink :to="{ name: 'employee', params: { login: e.login } }" class="row-btn">Открыть</RouterLink>
          <button class="row-btn" @click="editEmployee(e)">Изменить</button>
          <button class="row-btn row-btn-danger" @click="removeEmployee(e)">Удалить</button>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { apiDelete, apiGet, apiPost, apiPut } from '../api'
import { useToast } from '../composables/useToast'

const toast = useToast()
const departments = ref([])
const employees = ref([])

const emptyDept = { name: '', parent_id: null }
const deptForm = reactive({ ...emptyDept })
const deptEditing = ref(null)
const deptSaving = ref(false)

const emptyEmp = {
  login: '', full_name: '', title: '', email: '', department_id: null,
  phone: '', mobile: '', ip_phone: '', other_phone: '', sip_line: '',
  office: '', city: '',
}
const empForm = reactive({ ...emptyEmp })
const empEditing = ref(null)
const empSaving = ref(false)

const deptById = computed(() => new Map(departments.value.map((d) => [d.id, d])))

function deptLabel(d) {
  const parent = d.parent_id != null ? deptById.value.get(d.parent_id) : null
  return parent ? `${d.name} — ${parent.name}` : d.name
}

function numOrNull(v) {
  return v === '' || v == null ? null : Number(v)
}

async function load() {
  try {
    const data = await apiGet('/api/admin/directory')
    departments.value = data.departments
    employees.value = data.employees
  } catch (e) {
    toast.error(e.message)
  }
}

function resetDeptForm() {
  Object.assign(deptForm, emptyDept)
  deptEditing.value = null
}

function editDepartment(d) {
  deptEditing.value = d.id
  deptForm.name = d.name
  deptForm.parent_id = d.parent_id
}

async function saveDepartment() {
  deptSaving.value = true
  try {
    const body = { name: deptForm.name.trim(), parent_id: deptForm.parent_id }
    if (deptEditing.value) {
      await apiPut(`/api/admin/departments/${deptEditing.value}`, body)
    } else {
      await apiPost('/api/admin/departments', body)
    }
    resetDeptForm()
    await load()
    window.dispatchEvent(new Event('tree:reload'))
  } catch (e) {
    toast.error(e.message)
  } finally {
    deptSaving.value = false
  }
}

async function removeDepartment(d) {
  if (!confirm(`Удалить отдел «${d.name}»? Сотрудники останутся без отдела.`)) return
  try {
    await apiDelete(`/api/admin/departments/${d.id}`)
    if (deptEditing.value === d.id) resetDeptForm()
    await load()
    window.dispatchEvent(new Event('tree:reload'))
  } catch (e) {
    toast.error(e.message)
  }
}

function resetEmpForm() {
  Object.assign(empForm, emptyEmp)
  empEditing.value = null
}

function editEmployee(e) {
  empEditing.value = e.login
  for (const k of Object.keys(emptyEmp)) empForm[k] = e[k] ?? ''
  empForm.department_id = e.department_id ?? null
  empForm.login = e.login
}

function empPayload() {
  const body = {}
  for (const k of Object.keys(emptyEmp)) {
    if (k === 'department_id') body[k] = numOrNull(empForm[k])
    else body[k] = (empForm[k] || '').trim() || null
  }
  return body
}

async function saveEmployee() {
  empSaving.value = true
  try {
    if (empEditing.value) {
      await apiPut(`/api/admin/employees/${encodeURIComponent(empEditing.value)}`, empPayload())
    } else {
      await apiPost('/api/admin/employees', {
        login: empForm.login.trim(),
        ...empPayload(),
      })
    }
    resetEmpForm()
    await load()
    window.dispatchEvent(new Event('tree:reload'))
  } catch (e) {
    toast.error(e.message)
  } finally {
    empSaving.value = false
  }
}

async function removeEmployee(e) {
  if (!confirm(`Удалить сотрудника «${e.full_name}» (${e.login})?`)) return
  try {
    await apiDelete(`/api/admin/employees/${encodeURIComponent(e.login)}`)
    if (empEditing.value === e.login) resetEmpForm()
    await load()
    window.dispatchEvent(new Event('tree:reload'))
  } catch (e) {
    toast.error(e.message)
  }
}

onMounted(load)
</script>

<style scoped>
.manual {
  max-width: 860px;
  margin: 0 auto;
  padding: 24px 0 48px;
}

.manual-title {
  font-size: 22px;
  font-weight: 600;
  letter-spacing: -0.02em;
  color: var(--text-primary, #1c1917);
  margin: 0 0 8px;
}

.manual-hint {
  font-size: 13px;
  line-height: 1.5;
  color: var(--text-tertiary, #a8a29e);
  margin: 0 0 28px;
}

.block {
  margin-bottom: 36px;
}

.block-title {
  font-size: 11px;
  font-weight: 600;
  color: var(--text-tertiary, #a8a29e);
  text-transform: uppercase;
  letter-spacing: 0.08em;
  margin: 0 0 12px;
}

.dept-form {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.emp-form {
  margin-bottom: 12px;
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: 8px;
  margin-bottom: 10px;
}

.form-input {
  padding: 8px 12px;
  font-size: 13px;
  font-family: inherit;
  color: var(--text-primary, #1c1917);
  background: var(--bg-surface, #ffffff);
  border: 1px solid var(--border, #e7e5e4);
  border-radius: 8px;
  outline: none;
}

.form-input:focus {
  border-color: #93c5fd;
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.12);
}

.form-select {
  cursor: pointer;
}

.form-actions {
  display: flex;
  gap: 8px;
}

.form-btn {
  padding: 8px 16px;
  font-size: 13px;
  font-weight: 500;
  font-family: inherit;
  color: var(--text-on-accent, #ffffff);
  background: var(--accent, #1c1917);
  border: none;
  border-radius: 8px;
  cursor: pointer;
}

.form-btn:disabled {
  opacity: 0.5;
  cursor: default;
}

.form-btn-ghost {
  color: var(--text-secondary);
  background: var(--bg-subtle, #f5f5f4);
}

.list {
  background: var(--bg-surface, #ffffff);
  border: 1px solid var(--border, #e7e5e4);
  border-radius: 12px;
  overflow: hidden;
}

.list-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 16px;
  border-bottom: 1px solid var(--bg-subtle, #f5f5f4);
}

.list-row:last-child {
  border-bottom: none;
}

.row-main {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: baseline;
  gap: 8px;
  flex-wrap: wrap;
}

.row-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary, #1c1917);
}

.row-sub {
  font-size: 12px;
  color: var(--text-tertiary, #a8a29e);
}

.row-badge {
  font-size: 11px;
  padding: 1px 7px;
  border: 1px solid var(--border, #e7e5e4);
  border-radius: 6px;
  color: var(--text-tertiary, #a8a29e);
}

.row-btn {
  padding: 4px 10px;
  font-size: 12px;
  font-family: inherit;
  color: var(--text-secondary, #57534e);
  background: none;
  border: 1px solid var(--border, #e7e5e4);
  border-radius: 6px;
  cursor: pointer;
  text-decoration: none;
  white-space: nowrap;
}

.row-btn:hover {
  color: var(--text-primary, #1c1917);
  border-color: var(--border-strong, #d6d3d1);
}

.row-btn-danger:hover {
  color: #c92a2a;
  border-color: #c92a2a;
}

.empty {
  font-size: 13px;
  color: var(--text-tertiary, #a8a29e);
  padding: 8px 0;
}
</style>
