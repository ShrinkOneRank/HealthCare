<template>
  <div class="report-page">
    <div v-if="loading" class="overlay">
      <div class="overlay-box">
        <div class="spinner"></div>
        <div>正在生成报告，请稍候…</div>
      </div>
    </div>
    <div class="panel">
      <div class="panel-head">
        <div>
          <div class="eyebrow">报告</div>
          <h2>健康报告</h2>
          <div class="info">当前成员：{{memberName || '未选择'}} | ID: {{userId || '—'}} </div>
        </div>
        <button class="ghost" @click="router.push('/dashboard')">返回</button>
      </div>
      <div class="range-row">
        <label class="field">
          <span>开始日期</span>
          <input type="date" v-model="startDate" />
        </label>
        <label class="field">
          <span>结束日期</span>
          <input type="date" v-model="endDate" />
        </label>
        <button class="primary" @click="generate" :disabled="loading">生成报告</button>
      </div>
      <div v-if="message" class="message">{{message}}</div>
    </div>

    <div class="panel">
      <div class="panel-head">
        <div>
          <div class="eyebrow">历史</div>
          <h3>历史报告</h3>
        </div>
      </div>
      <div v-if="loadingHistory" class="loading">加载历史...</div>
      <div v-else-if="!reports.length" class="empty">暂无报告</div>
      <div v-else class="table-wrap">
        <table class="table">
          <thead>
            <tr><th>文件名</th><th>更新时间</th><th>大小</th><th>操作</th></tr>
          </thead>
          <tbody>
            <tr v-for="r in reports" :key="r.name">
              <td>{{r.name}}</td>
              <td>{{fmtTime(r.modified)}}</td>
              <td>{{fmtSize(r.size)}}</td>
              <td class="table-actions">
                <a class="link" :href="fileUrl(r.name)" target="_blank">查看/下载</a>
                <button class="ghost danger" @click="remove(r.name)" :disabled="loadingHistory || loading">删除</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import api from '../services/api'
import { useRouter } from 'vue-router'

const userId = ref(null)
const memberName = ref('')
const startDate = ref('')
const endDate = ref('')
const message = ref('')
const loading = ref(false)
const loadingHistory = ref(false)
const reports = ref([])
const router = useRouter()

onMounted(()=>{
  initUser()
})

async function initUser(){
  const stored = Number(localStorage.getItem('hc_userId') || '')
  if (!Number.isNaN(stored)) {
    userId.value = stored
    await loadMeName()
    loadHistory()
  } else {
    try {
      const me = await api.get('/api/auth/me')
      const first = me.data?.members?.[0]
      if (first) {
        userId.value = first.id
        memberName.value = first.name
        localStorage.setItem('hc_userId', String(first.id))
        loadHistory()
      }
    } catch(e) { console.error(e) }
  }
}

async function loadMeName(){
  try {
    const me = await api.get('/api/auth/me')
    const m = (me.data?.members || []).find(x=>x.id===userId.value)
    if (m) memberName.value = m.name
  } catch(e){ console.error(e) }
}

function fmtRange(s,e){
  return `${s} ~ ${e}`
}

function fmtDateTime(dt){
  if (!dt) return ''
  return dt.replace('T',' ')
}

function fmtTime(ms){
  if (!ms) return ''
  const d = new Date(ms)
  return `${d.getFullYear()}-${(d.getMonth()+1).toString().padStart(2,'0')}-${d.getDate().toString().padStart(2,'0')} ${d.getHours().toString().padStart(2,'0')}:${d.getMinutes().toString().padStart(2,'0')}`
}

function fmtSize(bytes){
  if (bytes === null || bytes === undefined) return ''
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024*1024) return `${(bytes/1024).toFixed(1)} KB`
  return `${(bytes/1024/1024).toFixed(1)} MB`
}

async function generate(){
  message.value=''
  if (!userId.value) { message.value='未选择成员'; return }
  if (!startDate.value || !endDate.value) { message.value='请选择时间段'; return }
  if (endDate.value < startDate.value) { message.value='结束日期需晚于开始日期'; return }
  loading.value = true
  message.value = '正在生成报告，请稍候...'
  try {
    const res = await api.post('/api/reports/generate', {
      userId: userId.value,
      startDate: startDate.value,
      endDate: endDate.value
    })
    message.value = '生成成功'
    await loadHistory()
  } catch(e){
    message.value = e?.response?.data || e.message
  } finally { loading.value = false }
}

async function loadHistory(){
  loadingHistory.value = true
  try {
    const res = await api.get('/api/reports/files')
    reports.value = res.data || []
  } catch(e){ console.error(e) }
  finally { loadingHistory.value = false }
}

function fileUrl(name){
  return `${api.defaults.baseURL}/reports/${encodeURIComponent(name)}`
}

async function remove(name){
  if (!confirm('确认删除该报告文件？')) return
  try {
    await api.delete(`/api/reports/file/by-name/${encodeURIComponent(name)}`)
    await loadHistory()
  } catch(e){ alert(e?.response?.data || e.message) }
}
</script>

<style scoped>
.report-page { max-width: 960px; margin: 24px auto; padding: 16px; border-radius: 12px; background: transparent; display:flex; flex-direction:column; gap:16px; }
.panel { background: rgba(255,255,255,0.9); padding: 14px; border-radius: 14px; box-shadow:0 18px 48px rgba(15,23,42,0.12); border:1px solid rgba(255,255,255,0.85); backdrop-filter: blur(6px); }
.panel-head { display:flex; align-items:center; justify-content:space-between; gap:12px; flex-wrap:wrap; }
.eyebrow { font-size:12px; letter-spacing:1px; color:#0ea5e9; text-transform:uppercase; font-weight:700; }
.info { font-size:13px; color:#475569; margin-top:4px; }
.range-row { display:flex; flex-wrap:wrap; gap:10px; align-items:flex-end; margin-top:10px; }
.field { display:flex; flex-direction:column; gap:6px; font-size:14px; color:#0f172a; background:rgba(255,255,255,0.7); border:1px solid #e2e8f0; border-radius:12px; padding:10px 12px; box-shadow: inset 0 1px 0 rgba(255,255,255,0.8); max-width:240px; }
.field span { font-weight:700; }
.field input { width:100%; padding:10px 12px; border-radius:10px; border:1px solid #cbd5e1; background:#f8fafc; transition: border 0.2s ease, box-shadow 0.2s ease; font-size:14px; }
.field input:focus { outline:none; border-color:#0ea5e9; box-shadow:0 0 0 3px rgba(14,165,233,0.18); background:#fff; }
.primary { padding:12px 16px; border:none; border-radius:12px; background:linear-gradient(120deg, #0f9f6e, #10b981); color:#fff; font-weight:700; cursor:pointer; box-shadow:0 12px 30px rgba(16,185,129,0.28); transition: transform 0.15s ease, box-shadow 0.2s ease; }
.primary:hover { transform: translateY(-1px); box-shadow:0 16px 36px rgba(16,185,129,0.24); }
.primary:active { transform: translateY(0); box-shadow:0 10px 24px rgba(15,23,42,0.2); }
.ghost { padding:9px 12px; border-radius:12px; border:1px solid rgba(15,23,42,0.12); background:rgba(255,255,255,0.72); cursor:pointer; box-shadow:0 10px 24px rgba(15,23,42,0.1); transition: all 0.2s ease; }
.ghost:hover { border-color:#0ea5e9; box-shadow:0 12px 30px rgba(14,165,233,0.18); transform: translateY(-1px); }
.ghost.danger { border-color:rgba(220,38,38,0.35); color:#b91c1c; }
.ghost.danger:hover { box-shadow:0 12px 30px rgba(220,38,38,0.18); }
.table-wrap { overflow:auto; border-radius:12px; border:1px solid #e2e8f0; background:rgba(255,255,255,0.78); box-shadow: inset 0 1px 0 rgba(255,255,255,0.9); margin-top:10px; }
.table { width:100%; border-collapse: collapse; }
.table th, .table td { border-bottom:1px solid #e2e8f0; padding:10px 12px; text-align:left; font-size:14px; }
.table th { background:rgba(248,250,252,0.9); font-weight:700; color:#0f172a; }
.table-actions { display:flex; gap:8px; flex-wrap:wrap; }
.link { color:#0ea5e9; text-decoration:none; font-weight:700; }
.link:hover { text-decoration:underline; }
.message { color:#d32f2f; margin-top:8px; font-weight:700; }
.loading, .empty { padding:10px 0; color:#475569; }
.empty { font-weight:600; }
.overlay { position:fixed; inset:0; background:rgba(15,23,42,0.18); backdrop-filter: blur(2px); display:flex; align-items:center; justify-content:center; z-index:50; }
.overlay-box { background:#fff; padding:18px 20px; border-radius:14px; box-shadow:0 18px 48px rgba(15,23,42,0.2); border:1px solid rgba(148,163,184,0.4); display:flex; align-items:center; gap:12px; font-weight:700; color:#0f172a; }
.spinner { width:20px; height:20px; border:3px solid #cbd5e1; border-top-color:#0ea5e9; border-radius:50%; animation: spin 1s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
</style>
