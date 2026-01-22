<template>
  <div class="history-page">
    <div class="card">
      <div class="card-head">
        <div>
          <div class="eyebrow">历史</div>
          <h2>历史记录</h2>
        </div>
        <button class="ghost" @click="goDashboard">返回仪表盘</button>
      </div>

      <div class="filters">
        <label class="field">
          <span>成员</span>
          <select v-model.number="userId">
            <option v-for="m in members" :key="m.id" :value="m.id">{{m.name}}</option>
          </select>
        </label>
        <button class="primary" @click="load">加载</button>
      </div>

      <div v-if="loading" class="loading">加载中...</div>
      <div v-else-if="measurements.length" class="table-wrap">
        <table class="table">
          <thead><tr><th>时间</th><th>体重</th><th>血压</th><th>血糖</th><th>睡眠</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="m in measurements" :key="m.id">
              <td>{{m.measuredAt}}</td>
              <td>{{m.weight}}</td>
              <td>{{m.systolic}} / {{m.diastolic}}</td>
              <td>{{m.glucose}}</td>
              <td>{{m.sleepHours}}</td>
              <td>
                <button class="ghost danger" @click="del(m.id)">删除</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-else class="empty">暂无数据</div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, watch } from 'vue'
import api from '../services/api'
import { useRouter } from 'vue-router'
const router = useRouter()
const userId = ref(null)
const measurements = ref([])
const loading = ref(false)
const members = ref([])

onMounted(()=>{
  loadMembers()
})

watch(userId, (val)=>{
  if (!val) return
  localStorage.setItem('hc_userId', String(val))
})

async function loadMembers(){
  try {
    const me = await api.get('/api/auth/me')
    const hid = me.data?.household?.id
    const storedUser = Number(localStorage.getItem('hc_userId') || '')
    if (hid) {
      const res = await api.get(`/api/users/household/${hid}`)
      members.value = res.data || []
      let selected = Number.isNaN(storedUser) ? null : storedUser
      if (selected && !members.value.some(m=>m.id===selected)) selected = null
      if (!selected && members.value.length) selected = members.value[0].id
      if (selected) {
        userId.value = selected
        localStorage.setItem('hc_userId', String(selected))
        await load()
      } else {
        userId.value = null
        measurements.value = []
      }
    }
  } catch(e) { console.error(e) }
}

async function load(){
  if (!userId.value) return
  loading.value = true
  try{
    const res = await api.get(`/api/measurements/user/${userId.value}`)
    measurements.value = res.data
  }catch(e){ console.error(e) }
  finally{ loading.value = false }
}

async function del(id){
  if (!confirm('确认删除该记录？')) return
  try{
    await api.delete(`/api/measurements/${id}`)
    load()
  }catch(e){ alert('删除失败') }
}

function goDashboard(){
  router.push('/dashboard')
}
</script>

<style scoped>
.history-page { min-height: 100vh; padding: 28px 16px; display:flex; justify-content:center; }
.card { width: 960px; max-width:100%; background: rgba(255,255,255,0.9); border:1px solid rgba(255,255,255,0.85); border-radius:18px; padding:20px; box-shadow:0 18px 48px rgba(15,23,42,0.16); backdrop-filter: blur(6px); }
.card-head { display:flex; justify-content:space-between; align-items:center; margin-bottom:14px; gap:12px; }
.eyebrow { font-size:12px; letter-spacing:1px; color:#0ea5e9; text-transform:uppercase; font-weight:700; }
.card h2 { margin:4px 0 0; font-size:22px; color:#0f172a; }
.filters { display:flex; gap:10px; align-items:flex-end; flex-wrap:wrap; margin-bottom:14px; }
.field { display:flex; flex-direction:column; gap:6px; font-size:14px; color:#0f172a; background:rgba(255,255,255,0.7); border:1px solid #e2e8f0; border-radius:12px; padding:10px 12px; box-shadow: inset 0 1px 0 rgba(255,255,255,0.8); max-width:320px; }
.field span { font-weight:700; }
.field select { width:100%; padding:10px 12px; border-radius:10px; border:1px solid #cbd5e1; background:#f8fafc; transition: border 0.2s ease, box-shadow 0.2s ease; font-size:14px; }
.field select:focus { outline:none; border-color:#0ea5e9; box-shadow:0 0 0 3px rgba(14,165,233,0.18); background:#fff; }
.primary { padding:12px 16px; border:none; border-radius:12px; background:linear-gradient(120deg, #0f9f6e, #10b981); color:#fff; font-weight:700; cursor:pointer; box-shadow:0 12px 30px rgba(16,185,129,0.28); transition: transform 0.15s ease, box-shadow 0.2s ease; }
.primary:hover { transform: translateY(-1px); box-shadow:0 16px 36px rgba(16,185,129,0.24); }
.primary:active { transform: translateY(0); box-shadow:0 10px 24px rgba(15,23,42,0.2); }
.ghost { padding:8px 12px; border-radius:12px; border:1px solid rgba(15,23,42,0.12); background:rgba(255,255,255,0.72); cursor:pointer; box-shadow:0 10px 24px rgba(15,23,42,0.1); transition: all 0.2s ease; }
.ghost:hover { border-color:#0ea5e9; box-shadow:0 12px 30px rgba(14,165,233,0.18); transform: translateY(-1px); }
.ghost.danger { border-color:rgba(220,38,38,0.35); color:#b91c1c; }
.ghost.danger:hover { box-shadow:0 12px 30px rgba(220,38,38,0.18); }
.table-wrap { overflow:auto; border-radius:12px; border:1px solid #e2e8f0; background:rgba(255,255,255,0.78); box-shadow: inset 0 1px 0 rgba(255,255,255,0.9); }
.table { width:100%; border-collapse:collapse; }
.table th, .table td { padding:10px 12px; text-align:left; border-bottom:1px solid #e2e8f0; font-size:14px; }
.table th { background:rgba(248,250,252,0.9); color:#0f172a; font-weight:700; }
.loading, .empty { padding:12px; color:#475569; }
.empty { font-weight:600; }

@media (max-width: 640px) {
  .card { padding:16px; }
  .filters { align-items:stretch; }
  .field { width:100%; max-width:none; }
}
</style>
