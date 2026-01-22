<template>
  <div class="users-page">
    <div class="card">
      <div class="card-head">
        <div>
          <div class="eyebrow">家庭</div>
          <h2>用户管理</h2>
          <div class="sub">当前家庭：{{ householdName || '未获取' }}</div>
        </div>
        <div class="head-actions">
          <button class="ghost" @click="goDashboard">返回仪表盘</button>
          <button class="primary" @click="load">刷新成员</button>
        </div>
      </div>

      <div class="section">
        <div class="section-head">
          <div>
            <div class="eyebrow">新增</div>
            <h3>新增成员</h3>
          </div>
        </div>
        <div class="form-grid">
          <label class="field"><span>姓名</span><input v-model="name" /></label>
          <label class="field"><span>手机号</span><input v-model="phone" /></label>
          <label class="field"><span>年龄</span><input v-model.number="age" type="number" /></label>
          <label class="field"><span>出生日期</span><input type="date" v-model="birthDate" /></label>
          <label class="field"><span>血型</span>
            <select v-model="bloodType">
              <option value="">请选择</option>
              <option>A</option>
              <option>B</option>
              <option>AB</option>
              <option>O</option>
            </select>
          </label>
          <label class="field"><span>身高 (cm)</span><input v-model.number="height" type="number" /></label>
          <label class="field"><span>体重 (kg)</span><input v-model.number="weight" type="number" /></label>
          <label class="field"><span>过敏史</span><input v-model="allergies" placeholder="如：花粉/药物" /></label>
          <label class="field"><span>既往重大疾病史</span><input v-model="majorIllnessHistory" placeholder="如：糖尿病、心脏病" /></label>
          <label class="field"><span>与户主关系</span><input v-model="relationToOwner" placeholder="如：配偶、子女" /></label>
        </div>
        <div class="actions">
          <button class="primary" @click="add">添加成员</button>
        </div>
        <div v-if="msg" class="alert">{{msg}}</div>
      </div>

      <div class="section">
        <div class="section-head">
          <div>
            <div class="eyebrow">成员</div>
            <h3>成员列表</h3>
          </div>
        </div>
        <div class="table-wrap" v-if="members.length">
          <table class="table">
            <thead><tr><th>姓名</th><th>手机号</th><th>关系</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="m in members" :key="m.id">
                <td>{{m.name}}</td>
                <td>{{m.phone}}</td>
                <td>{{m.isOwner ? '户主' : (m.relationToOwner || '')}}</td>
                <td class="table-actions">
                  <button class="ghost" @click="switchUser(m)">切换</button>
                  <button class="ghost danger" @click="remove(m.id)">删除</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="empty">暂无成员</div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import api from '../services/api'
const router = useRouter()
const householdId = ref(null)
const householdName = ref('')
const members = ref([])
const name = ref('')
const phone = ref('')
const age = ref(null)
const birthDate = ref('')
const bloodType = ref('')
const height = ref(null)
const weight = ref(null)
const allergies = ref('')
const majorIllnessHistory = ref('')
const relationToOwner = ref('')
const msg = ref('')

function sortMembers(list){
  return [...(list || [])].sort((a,b)=>{
    const oa = a && a.isOwner ? 1 : 0
    const ob = b && b.isOwner ? 1 : 0
    if (oa !== ob) return ob - oa // 户主在前
    return (a?.id || 0) - (b?.id || 0)
  })
}


function calcAge(dateStr){
  if (!dateStr) return null
  const dob = new Date(dateStr)
  if (isNaN(dob.getTime())) return null
  const today = new Date()
  let years = today.getFullYear() - dob.getFullYear()
  const m = today.getMonth() - dob.getMonth()
  if (m < 0 || (m === 0 && today.getDate() < dob.getDate())) years--
  return years >= 0 ? years : null
}

watch(birthDate, (v)=>{
  const computedAge = calcAge(v)
  if (computedAge !== null) age.value = computedAge
})

async function load(){
  if (!householdId.value) return
  const res = await api.get(`/api/users/household/${householdId.value}`)
  members.value = sortMembers(res.data)
}

async function add(){
  msg.value = ''
  if (!householdId.value || !name.value || !phone.value) { msg.value='请填写家庭ID、姓名与手机号'; return }
  try{
    const payload = {
      name: name.value,
      phone: phone.value,
      age: age.value,
      birthDate: birthDate.value,
      bloodType: bloodType.value,
      height: height.value,
      weight: weight.value,
      allergies: allergies.value,
      majorIllnessHistory: majorIllnessHistory.value,
      relationToOwner: relationToOwner.value,
      household: { id: householdId.value }
    }
    await api.post('/api/users/register', payload)
    msg.value = '添加成功'
    name.value = ''
    phone.value = ''
    load()
  }catch(e){ msg.value = e?.response?.data || e.message }
}

function goDashboard(){
  router.push('/dashboard')
}

function switchUser(m) {
  if (!m || !m.id) return
  localStorage.setItem('hc_userId', m.id)
  if (m.phone) localStorage.setItem('hc_phone', m.phone)
  if (m.name) localStorage.setItem('hc_selectedName', m.name)
  msg.value = `已切换到 ${m.name || m.id}`
  router.push('/dashboard')
}

onMounted(async ()=>{
  try {
    const res = await api.get('/api/auth/me')
    const data = res.data || {}
    if (data.household?.id) {
      householdId.value = data.household.id
      householdName.value = data.household.name || ''
      await load()
    } else {
      msg.value = '未找到当前家庭，请先完成建档'
    }
  } catch(e) {
    msg.value = e?.response?.data || e.message
  }
})
async function remove(id){
  if (!confirm('确认删除该成员？')) return
  try{
    await api.delete(`/api/users/${id}`)
    load()
  }catch(e){ alert('删除失败') }
}
</script>

<style scoped>
.users-page { min-height: 100vh; padding: 28px 16px; display:flex; justify-content:center; }
.card { width: 1080px; max-width:100%; background: rgba(255,255,255,0.9); border:1px solid rgba(255,255,255,0.85); border-radius:18px; padding:20px; box-shadow:0 18px 48px rgba(15,23,42,0.16); backdrop-filter: blur(6px); }
.card-head { display:flex; justify-content:space-between; align-items:center; gap:12px; margin-bottom:12px; }
.eyebrow { font-size:12px; letter-spacing:1px; color:#0ea5e9; text-transform:uppercase; font-weight:700; }
.card h2 { margin:4px 0 0; font-size:22px; color:#0f172a; }
.sub { margin-top:6px; color:#475569; font-size:13px; }
.head-actions { display:flex; gap:10px; align-items:center; }
.section { margin-top:16px; padding-top:12px; border-top:1px solid #e2e8f0; }
.section-head h3 { margin:2px 0 10px; font-size:18px; color:#0f172a; }
.form-grid { display:grid; gap:12px; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); margin-top:10px; }
.field { display:flex; flex-direction:column; gap:6px; font-size:14px; color:#0f172a; background:rgba(255,255,255,0.7); border:1px solid #e2e8f0; border-radius:12px; padding:10px 12px; box-shadow: inset 0 1px 0 rgba(255,255,255,0.8); }
.field span { font-weight:700; }
.field input, .field select { width:100%; max-width:200px; align-self:flex-start; padding:10px 12px; border-radius:10px; border:1px solid #cbd5e1; background:#f8fafc; transition: border 0.2s ease, box-shadow 0.2s ease; font-size:14px; }
.field input:focus, .field select:focus { outline:none; border-color:#0ea5e9; box-shadow:0 0 0 3px rgba(14,165,233,0.18); background:#fff; }
.actions { margin-top:12px; display:flex; justify-content:flex-end; }
.primary { padding:12px 16px; border:none; border-radius:12px; background:linear-gradient(120deg, #0f9f6e, #10b981); color:#fff; font-weight:700; cursor:pointer; box-shadow:0 12px 30px rgba(16,185,129,0.28); transition: transform 0.15s ease, box-shadow 0.2s ease; }
.primary:hover { transform: translateY(-1px); box-shadow:0 16px 36px rgba(16,185,129,0.24); }
.primary:active { transform: translateY(0); box-shadow:0 10px 24px rgba(15,23,42,0.2); }
.ghost { padding:9px 12px; border-radius:12px; border:1px solid rgba(15,23,42,0.12); background:rgba(255,255,255,0.72); cursor:pointer; box-shadow:0 10px 24px rgba(15,23,42,0.1); transition: all 0.2s ease; }
.ghost:hover { border-color:#0ea5e9; box-shadow:0 12px 30px rgba(14,165,233,0.18); transform: translateY(-1px); }
.ghost.danger { border-color:rgba(220,38,38,0.35); color:#b91c1c; }
.ghost.danger:hover { box-shadow:0 12px 30px rgba(220,38,38,0.18); }
.table-wrap { margin-top:6px; overflow:auto; border-radius:12px; border:1px solid #e2e8f0; background:rgba(255,255,255,0.78); box-shadow: inset 0 1px 0 rgba(255,255,255,0.9); }
.table { width:100%; border-collapse:collapse; }
.table th, .table td { padding:10px 12px; text-align:left; border-bottom:1px solid #e2e8f0; font-size:14px; }
.table th { background:rgba(248,250,252,0.9); color:#0f172a; font-weight:700; }
.table-actions { display:flex; gap:8px; flex-wrap:wrap; }
.empty { padding:12px; color:#475569; font-weight:600; }

@media (max-width: 680px) {
  .card { padding:16px; }
  .card-head { align-items:flex-start; flex-direction:column; }
  .head-actions { width:100%; justify-content:flex-start; flex-wrap:wrap; }
  .form-grid { grid-template-columns: 1fr; }
}
</style>
