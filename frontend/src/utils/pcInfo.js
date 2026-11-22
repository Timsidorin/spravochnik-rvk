// Разбор AD-атрибута info. Форматы:
//   "KOMS-N014"
//   "2026/11/19 11:23:01 <logoff> @ KOMS-N014"
const RE = /^(?:(\d{4})\/(\d{2})\/(\d{2})\s+(\d{2}:\d{2})(?::(\d{2}))?\s*<(logon|logoff|login)>\s*@\s*)?(\S+)\s*$/i

export function parsePcInfo(notes) {
  if (!notes) return null
  const m = RE.exec(notes.trim())
  if (!m) return { pc: notes.trim(), action: null, at: null }
  const [, y, mo, d, hm, s, action, pc] = m
  return {
    pc,
    action: action ? (action.toLowerCase() === 'logoff' ? 'logoff' : 'logon') : null,
    at: y ? new Date(+y, +mo - 1, +d, ...hm.split(':').map(Number), +(s || 0)) : null,
  }
}

export function formatPcInfo(notes) {
  const info = parsePcInfo(notes)
  if (!info) return ''
  if (!info.at) return info.pc
  const date = info.at.toLocaleDateString('ru-RU', { day: '2-digit', month: '2-digit' })
  const time = info.at.toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' })
  const action = info.action === 'logon' ? 'вход' : info.action === 'logoff' ? 'выход' : ''
  return `${info.pc} · ${action} ${date} ${time}`.trim()
}
