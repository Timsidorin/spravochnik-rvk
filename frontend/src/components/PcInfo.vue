<template>
  <span v-if="pcInfo" class="pc-info" :title="notes">
    <span class="pc-name">{{ pcInfo.pc }}</span>
    <span v-if="pcInfo.action" class="pc-event" :class="pcInfo.action">
      {{ eventText }}
    </span>
  </span>
</template>

<script setup>
import { computed } from 'vue'
import { parsePcInfo } from '../utils/pcInfo'

const props = defineProps({ notes: { type: String, default: '' } })

const pcInfo = computed(() => parsePcInfo(props.notes))

const eventText = computed(() => {
  if (!pcInfo.value?.at) return ''
  const date = pcInfo.value.at.toLocaleDateString('ru-RU', { day: '2-digit', month: '2-digit' })
  const time = pcInfo.value.at.toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' })
  const action = pcInfo.value.action === 'logon' ? 'вход' : 'выход'
  return `${action} ${date} ${time}`
})
</script>

<style scoped>
.pc-info {
  display: inline-flex;
  align-items: baseline;
  gap: 5px;
  min-width: 0;
  font-size: 12px;
  font-weight: 400;
  color: var(--text-faint, #8a94a6);
  white-space: nowrap;
}

.pc-name {
  overflow: hidden;
  text-overflow: ellipsis;
}

.pc-event {
  flex-shrink: 0;
  font-size: 11px;
  padding: 0 6px;
  border-radius: 8px;
  line-height: 16px;
}

.pc-event.logon {
  color: #4a9e6b;
  background: rgba(74, 158, 107, 0.12);
}

.pc-event.logoff {
  color: var(--text-faint, #8a94a6);
  background: rgba(138, 148, 166, 0.12);
}
</style>
