<template>
  <div class="record-page">
    <div class="card">
      <div class="card-head">
        <div>
          <div class="eyebrow">录入</div>
          <h2>数据录入</h2>
        </div>
        <button class="ghost" @click="goDashboard">返回仪表盘</button>
      </div>

      <div class="grid">
        <label class="field">
          <span>目标成员</span>
          <select v-model.number="userId">
            <option v-for="m in members" :key="m.id" :value="m.id">{{m.name}}</option>
          </select>
        </label>
        <label class="field">
          <span>体重 (kg)</span>
          <input v-model.number="weight" type="number" placeholder="如 60" />
        </label>
        <label class="field">
          <span>收缩压</span>
          <input v-model.number="systolic" type="number" placeholder="如 120" />
        </label>
        <label class="field">
          <span>舒张压</span>
          <input v-model.number="diastolic" type="number" placeholder="如 80" />
        </label>
        <label class="field">
          <span>血糖</span>
          <input v-model.number="glucose" type="number" placeholder="如 5.6" />
        </label>
        <label class="field">
          <span>睡眠 (小时)</span>
          <input v-model.number="sleepHours" type="number" step="0.1" placeholder="如 7.5" />
        </label>
      </div>

      <div class="actions">
        <button class="primary" @click="submit">提交</button>
      </div>
      <div v-if="message" class="alert">{{message}}</div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, watch } from 'vue'
import api from '../services/api'
import { useRouter } from 'vue-router'
const router = useRouter()

const userId = ref(null)
const members = ref([])
const weight = ref(null)
const systolic = ref(null)
const diastolic = ref(null)
const glucose = ref(null)
const sleepHours = ref(null)
const message = ref('')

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
      }
    }
  } catch(e) {
    console.error(e)
  }
}

async function submit(){
  message.value = ''
  if (!userId.value || Number.isNaN(Number(userId.value))) { message.value='请选择成员'; return }
  const payload = { weight: weight.value, systolic: systolic.value, diastolic: diastolic.value, glucose: glucose.value, sleepHours: sleepHours.value }
  try{
    const res = await api.post(`/api/measurements/add/${userId.value}`, payload)
    router.push('/history')
  }catch(e){ message.value = e?.response?.data || e.message }
}

function goDashboard(){
  router.push('/dashboard')
}
</script>

<style scoped>
.record-page { min-height: 100vh; padding: 28px 16px; display:flex; justify-content:center; }
.card { width: 760px; max-width:100%; background: rgba(255,255,255,0.9); border:1px solid rgba(255,255,255,0.8); border-radius:18px; padding:20px 20px 16px; box-shadow:0 18px 48px rgba(15,23,42,0.16); backdrop-filter: blur(6px); }
.card-head { display:flex; justify-content:space-between; align-items:center; margin-bottom:14px; gap:12px; }
.eyebrow { font-size:12px; letter-spacing:1px; color:#0ea5e9; text-transform:uppercase; font-weight:700; }
.card h2 { margin:4px 0 0; font-size:22px; color:#0f172a; }
.grid { display:flex; flex-direction:column; gap:12px; }
.field { display:flex; flex-direction:column; gap:6px; font-size:14px; color:#0f172a; background:rgba(255,255,255,0.7); border:1px solid #e2e8f0; border-radius:12px; padding:10px 12px; box-shadow: inset 0 1px 0 rgba(255,255,255,0.8); max-width: 480px; }
.field span { font-weight:700; color:#0f172a; }
.field input, .field select { width:100%; max-width: 360px; align-self:flex-start; padding:10px 12px; border-radius:10px; border:1px solid #cbd5e1; background:#f8fafc; transition: border 0.2s ease, box-shadow 0.2s ease; font-size:14px; }
.field input:focus, .field select:focus { outline:none; border-color:#0ea5e9; box-shadow:0 0 0 3px rgba(14,165,233,0.18); background:#fff; }
.actions { margin-top:12px; display:flex; justify-content:flex-end; }
.primary { padding:12px 16px; border:none; border-radius:12px; background:linear-gradient(120deg, #0f9f6e, #10b981); color:#fff; font-weight:700; cursor:pointer; box-shadow:0 12px 30px rgba(16,185,129,0.28); transition: transform 0.15s ease, box-shadow 0.2s ease; }
.primary:hover { transform: translateY(-1px); box-shadow:0 16px 36px rgba(16,185,129,0.24); }
.primary:active { transform: translateY(0); box-shadow:0 10px 24px rgba(15,23,42,0.2); }
.ghost { padding:10px 14px; border-radius:12px; border:1px solid rgba(15,23,42,0.12); background:rgba(255,255,255,0.72); cursor:pointer; box-shadow:0 10px 24px rgba(15,23,42,0.1); transition: all 0.2s ease; }
.ghost:hover { border-color:#0ea5e9; box-shadow:0 12px 30px rgba(14,165,233,0.18); transform: translateY(-1px); }
.alert { margin-top:10px; padding:12px; border-radius:12px; background:rgba(220,38,38,0.08); color:#b91c1c; border:1px solid rgba(220,38,38,0.32); font-size:14px; }

@media (max-width: 600px) {
  .card { padding:18px 14px; }
  .card-head { align-items:flex-start; }
}
</style>
