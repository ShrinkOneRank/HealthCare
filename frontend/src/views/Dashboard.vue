<template>
  <div class="dashboard-wrap">
    <div class="top-bar">
      <div class="identity">
        <div class="title">智能健康管理</div>
        <div class="subtitle">家庭：{{household?.name || '—'}} | 户主：{{owner?.name || '—'}}</div>
      </div>
      <button class="text-btn" @click="logout">退出</button>
    </div>

    <div v-if="!showTrend" class="circle-stage">
      <div class="circle">
          <div class="ring">
          <div class="ring-seg seg-top" @click="goRecord"></div>
          <div class="ring-seg seg-right" @click="goHistory"></div>
          <div class="ring-seg seg-bottom" @click="goReport"></div>
          <div class="ring-seg seg-left" @click="goUserManage"></div>
          <div class="seg-label label-top">数据录入</div>
          <div class="seg-label label-right">历史数据</div>
          <div class="seg-label label-bottom">健康报告</div>
          <div class="seg-label label-left">用户管理</div>
        </div>

        <div class="inner-circle">
          <div class="hello">您好，</div>
          <div class="name">{{selectedMember?.name || '未选择'}}</div>
        </div>
      </div>
      <button class="ghost-btn trend-toggle" @click="showTrend = true">健康趋势</button>
    </div>

    <div v-else class="trend-area">
      <button class="ghost-btn back-btn" @click="showTrend = false">返回仪表盘</button>
      <div class="trend-cards" v-if="!selectedMemberId">未选择成员，无法加载数据</div>
      <div class="trend-cards" v-else-if="!recent.length">暂无数据</div>
      <div class="trend-cards" v-else>
        <div class="metric-card">
          <div class="metric-head">
            <div>血压 (mmHg)</div>
            <div class="legend">
              <span class="legend-box sys"></span><span>收缩压</span>
              <span class="legend-box dia"></span><span>舒张压</span>
            </div>
          </div>
          <small>正常范围: 收缩压 90-140 / 舒张压 60-90</small>
          <div class="chart-row">
            <div class="axis">
              <div v-for="t in bpTicks" :key="`bp-t-${t}`" class="tick">{{t}}</div>
            </div>
            <div class="bar-group">
              <div v-for="m in recent" :key="m.id" class="bar-item" :class="bpClass(m)">
                <div class="bar-pair">
                  <div class="bar-col">
                    <div class="value">{{m.systolic}} mmHg</div>
                    <div class="bar sys" :style="{height: barHeight(m.systolic, maxBp)}" title="收缩压"></div>
                  </div>
                  <div class="bar-col">
                    <div class="value">{{m.diastolic}} mmHg</div>
                    <div class="bar dia" :style="{height: barHeight(m.diastolic, maxBp)}" title="舒张压"></div>
                  </div>
                </div>
                <div class="label date">{{fmt(m.measuredAt)}}</div>
              </div>
            </div>
          </div>
        </div>

        <div class="metric-card">
          <div class="metric-head">
            <div>血糖 (mmol/L)</div>
          </div>
          <small>正常范围: 3.9 - 6.1</small>
          <div class="chart-row">
            <div class="axis">
              <div v-for="t in gluTicks" :key="`g-t-${t}`" class="tick">{{t}}</div>
            </div>
            <div class="bar-group">
              <div v-for="m in recent" :key="`g-${m.id}`" class="bar-item" :class="gluClass(m.glucose)">
                <div class="value">{{m.glucose}} mmol/L</div>
                <div class="bar single" :style="{height: barHeight(m.glucose, maxGlu)}" title="血糖值"></div>
                <div class="label date">{{fmt(m.measuredAt)}}</div>
              </div>
            </div>
          </div>
        </div>

        <div class="metric-card">
          <div class="metric-head">
            <div>睡眠时长 (小时)</div>
          </div>
          <small>推荐范围: 7 - 9</small>
          <div class="chart-row">
            <div class="axis">
              <div v-for="t in sleepTicks" :key="`s-t-${t}`" class="tick">{{t}}</div>
            </div>
            <div class="bar-group">
              <div v-for="m in recent" :key="`s-${m.id}`" class="bar-item" :class="sleepClass(m.sleepHours)">
                <div class="value">{{m.sleepHours}} 小时</div>
                <div class="bar single" :style="{height: barHeight(m.sleepHours, maxSleep)}" title="睡眠时长"></div>
                <div class="label date">{{fmt(m.measuredAt)}}</div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

  </div>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import api from '../services/api'

const router = useRouter()
const loading = ref(false)
const household = ref(null)
const owner = ref(null)
const members = ref([])
const measurements = ref([])
const selectedMemberId = ref(null)
const selectedMember = computed(()=> members.value.find(m=>m.id===selectedMemberId.value))
const showTrend = ref(false)

const recent = computed(()=> measurements.value.slice(-12))
const maxSys = computed(()=> Math.max(140, ...recent.value.map(m=>m.systolic||0)))
const maxDia = computed(()=> Math.max(90, ...recent.value.map(m=>m.diastolic||0)))
const maxBp = computed(()=> Math.max(maxSys.value, maxDia.value))
const maxGlu = computed(()=> Math.max(7, ...recent.value.map(m=>m.glucose||0)))
const maxSleep = computed(()=> Math.max(8, ...recent.value.map(m=>m.sleepHours||0)))
const bpTicks = computed(()=> makeTicks(maxBp.value, 20))
const gluTicks = computed(()=> makeTicks(maxGlu.value, 1))
const sleepTicks = computed(()=> makeTicks(maxSleep.value, 1))

function logout() {
  localStorage.removeItem('hc_phone')
  localStorage.removeItem('hc_token')
  localStorage.removeItem('hc_userId')
  router.push('/')
}

function goRecord(){ router.push('/record') }
function goHistory(){ router.push('/history') }
function goReport(){ router.push('/report') }
function goUserManage(){
  if (household.value?.id) {
    localStorage.setItem('hc_householdId', household.value.id)
  }
  if (owner.value?.name) {
    localStorage.setItem('hc_ownerName', owner.value.name)
  }
  router.push({ path: '/users', query: household.value?.id ? { hid: household.value.id } : {} })
}

onMounted(async ()=>{
  const token = localStorage.getItem('hc_token')
  if (!token) { router.push('/'); return }
  loading.value = true
  try {
    const res = await api.get('/api/auth/me', {
      headers: { Authorization: `Bearer ${token}` }
    })
    const data = res.data || {}
    if (data.needProfile) {
      router.push({ path: '/setup' })
      return
    }
    household.value = data.household || null
    owner.value = data.owner || null
    members.value = data.members || []
    pickMember()
    await loadMeasurements()
  } catch (err) {
    console.error(err)
    router.push('/')
  } finally { loading.value = false }
})

function pickMember(){
  const stored = Number(localStorage.getItem('hc_userId') || '')
  let candidate = Number.isNaN(stored) ? null : stored
  if (candidate && !members.value.some(m=>m.id===candidate)) candidate = null
  if (!candidate) {
    if (owner.value?.id) candidate = owner.value.id
    else if (members.value.length) candidate = members.value[0].id
  }
  if (candidate) {
    selectedMemberId.value = candidate
    localStorage.setItem('hc_userId', String(candidate))
  }
}

async function loadMeasurements(){
  if (!selectedMemberId.value) return
  try {
    const res = await api.get(`/api/measurements/user/${selectedMemberId.value}`)
    measurements.value = res.data || []
  } catch(e){ console.error(e) }
}

function barHeight(val, max){
  if (!max) return '8px'
  return `${Math.max(8, Math.round((val / max) * 120))}px`
}

function fmt(dateStr){
  if (!dateStr) return ''
  const d = new Date(dateStr)
  if (isNaN(d.getTime())) return dateStr
  return `${d.getMonth()+1}/${d.getDate()}`
}

function inRange(val, low, high){
  if (val === null || val === undefined) return false
  return val >= low && val <= high
}

function bpClass(m){
  const ok = inRange(m.systolic, 90, 140) && inRange(m.diastolic, 60, 90)
  return ok ? '' : 'warn'
}

function gluClass(v){
  return inRange(v, 3.9, 6.1) ? '' : 'warn'
}

function sleepClass(v){
  return inRange(v, 7, 9) ? '' : 'warn'
}

function makeTicks(max, step){
  if (!max) return []
  const top = Math.max(max, step * 2)
  const s = Math.max(step, Math.ceil(top / 4 / step) * step)
  const ticks = []
  for (let v = Math.ceil(top / s) * s; v >= 0 && ticks.length < 6; v -= s) {
    ticks.push(v)
  }
  return ticks
}
</script>

<style scoped>
.dashboard-wrap { min-height: 100vh; padding: 28px; display: flex; flex-direction: column; color:#0f172a; background: transparent; }
.top-bar { display:flex; justify-content:space-between; align-items:center; margin-bottom: 12px; }
.identity .title { font-size:22px; font-weight:800; letter-spacing:0.3px; }
.identity .subtitle { font-size:13px; color:#475569; margin-top:4px; }
.text-btn { background:rgba(255,255,255,0.72); border:1px solid rgba(15,23,42,0.12); padding:8px 14px; border-radius:18px; cursor:pointer; color:#0f172a; font-weight:600; box-shadow:0 10px 26px rgba(15,23,42,0.08); transition:all 0.2s ease; }
.text-btn:hover { border-color:rgba(14,165,233,0.4); box-shadow:0 12px 30px rgba(14,165,233,0.18); transform: translateY(-1px); }
.circle-stage { flex:1; display:flex; align-items:center; justify-content:center; position:relative; padding:40px 12px; }
.circle { width:420px; height:420px; border-radius:50%; position:relative; background: radial-gradient(circle at 30% 30%, rgba(255,255,255,0.75), rgba(255,255,255,0.35)); box-shadow:0 24px 70px rgba(15,23,42,0.16);
  display:flex; align-items:center; justify-content:center; border:1px solid rgba(255,255,255,0.6); }
.ring { position:absolute; inset:0; border-radius:50%; z-index:1; }
.ring-seg { position:absolute; inset:0; border-radius:50%; background:rgba(255,255,255,0.7); border:1px solid rgba(255,255,255,0.9); backdrop-filter: blur(4px); transition: background 0.25s ease, transform 0.25s ease, box-shadow 0.25s ease;
  mask-image: radial-gradient(circle at 50% 50%, transparent 0 42%, #000 43% 100%);
  -webkit-mask-image: radial-gradient(circle at 50% 50%, transparent 0 42%, #000 43% 100%);
  overflow:hidden;
}
.ring-seg::after { content:''; position:absolute; inset:-12%; border-radius:50%; background:radial-gradient(circle at 50% 50%, rgba(14,165,233,0.32), transparent 68%); opacity:0; transform:scale(0.96); transition: opacity 0.25s ease, transform 0.25s ease; }
.ring-seg.seg-top { clip-path: polygon(50% 50%, 100% 0, 0 0); }
.ring-seg.seg-right { clip-path: polygon(50% 50%, 100% 0, 100% 100%); }
.ring-seg.seg-bottom { clip-path: polygon(50% 50%, 0 100%, 100% 100%); }
.ring-seg.seg-left { clip-path: polygon(50% 50%, 0 0, 0 100%); }
.ring-seg:hover { background:rgba(255,255,255,0.96); transform: translateY(-3px) scale(1.03); cursor:pointer; box-shadow:0 16px 38px rgba(15,23,42,0.2), inset 0 0 0 1px rgba(14,165,233,0.45); }
.ring-seg:hover::after { opacity:1; transform:scale(1.04); }
.ring-seg.seg-top:hover ~ .label-top {
  color:#0ea5e9;
  transform: translate(-50%, -50%) scale(1.06);
  filter: drop-shadow(0 2px 6px rgba(14,165,233,0.35));
}
.ring-seg.seg-right:hover ~ .label-right {
  color:#0ea5e9;
  transform: translate(50%, -50%) scale(1.06);
  filter: drop-shadow(0 2px 6px rgba(14,165,233,0.35));
}
.ring-seg.seg-bottom:hover ~ .label-bottom {
  color:#0ea5e9;
  transform: translate(-50%, 50%) scale(1.06);
  filter: drop-shadow(0 2px 6px rgba(14,165,233,0.35));
}
.ring-seg.seg-left:hover ~ .label-left {
  color:#0ea5e9;
  transform: translate(-50%, -50%) scale(1.06);
  filter: drop-shadow(0 2px 6px rgba(14,165,233,0.35));
}
.seg-label { position:absolute; color:#0f172a; font-weight:700; text-shadow:0 1px 2px rgba(255,255,255,0.6); pointer-events:none; transition: color 0.2s ease, transform 0.2s ease, filter 0.2s ease; }
.label-top { left:50%; top:14%; transform:translate(-50%, -50%); }
.label-right { right:12%; top:50%; transform:translate(50%, -50%); }
.label-bottom { left:50%; bottom:10%; transform:translate(-50%, 50%); }
.label-left { left:12%; top:50%; transform:translate(-50%, -50%); }
.inner-circle { position:relative; z-index:2; width:180px; height:180px; border-radius:50%; background:#0f172a; color:#fff; display:flex; flex-direction:column; align-items:center; justify-content:center;
  box-shadow: inset 0 0 30px rgba(255,255,255,0.12), 0 12px 30px rgba(15,23,42,0.2); text-align:center; padding:12px; }
.hello { font-size:15px; opacity:0.9; }
.name { margin-top:6px; font-size:20px; font-weight:800; }
.ghost-btn { background:rgba(255,255,255,0.64); border:1px solid rgba(14,165,233,0.35); color:#0f172a; padding:10px 16px; border-radius:16px; cursor:pointer; backdrop-filter: blur(4px); box-shadow:0 12px 30px rgba(14,165,233,0.18); transition:all 0.2s ease; }
.ghost-btn:hover { box-shadow:0 14px 36px rgba(16,185,129,0.22); transform: translateY(-1px); }
.trend-toggle { position:absolute; right:24px; bottom:24px; }
.trend-area { margin-top:24px; position:relative; padding:12px; }
.back-btn { position:absolute; left:0; top:-8px; }
.trend-cards { display:flex; flex-direction:column; gap:14px; margin-top:32px; }
.metric-card { margin-top:12px; border:1px solid rgba(255,255,255,0.8); padding:10px; border-radius:12px; background:rgba(255,255,255,0.78); box-shadow:0 8px 30px rgba(0,0,0,0.08); }
.metric-head { display:flex; justify-content:space-between; align-items:center; margin-bottom:6px; font-weight:600; }
.metric-head small { font-weight:400; color:#666; }
.legend { display:flex; gap:6px; align-items:center; font-size:12px; color:#555; }
.legend-box { display:inline-block; width:12px; height:12px; border-radius:3px; }
.legend-box.sys { background:#4caf50; }
.legend-box.dia { background:#2196f3; }
.legend-box.single { background:#ff9800; }
.chart-row { display:grid; grid-template-columns:40px 1fr; gap:12px; align-items:flex-end; margin-top:6px; position:relative; }
.axis { position:relative; width:40px; min-height:150px; padding:0 6px 36px 0; display:flex; flex-direction:column; justify-content:space-between; align-items:flex-end; font-size:12px; color:#888; box-sizing:border-box; }
.axis::after { content:''; position:absolute; right:0; top:0; bottom:36px; width:1px; background:#ccc; }
.axis .tick { line-height:1; }
.bar-group { position:relative; display:flex; gap:10px; align-items:flex-end; min-height:150px; flex:1; padding-bottom:36px; box-sizing:border-box; }
.bar-group::after { content:''; position:absolute; left:0; right:0; bottom:36px; height:1px; background:#ccc; }
.bar-item { position:relative; display:flex; flex-direction:column; align-items:center; gap:6px; min-width:52px; color:#333; padding-bottom:18px; }
.bar-pair { display:flex; gap:6px; align-items:flex-end; }
.bar-col { display:flex; flex-direction:column; align-items:center; gap:4px; }
.bar { width:12px; background:#4caf50; border-radius:4px 4px 0 0; }
.bar.dia { width:10px; background:#2196f3; margin-top:2px; }
.bar.single { width:14px; background:#ff9800; }
.label { font-size:12px; color:#666; }
.label.date { position:absolute; bottom:-18px; left:50%; transform:translateX(-50%); }
.value { font-size:12px; }
.warn .bar, .warn .bar.dia, .warn .bar.single { background:#d32f2f !important; }
.warn .value { color:#d32f2f; }

@media (max-width: 768px) {
  .circle { width:320px; height:320px; }
  .seg-label { font-size:13px; }
  .inner-circle { width:150px; height:150px; }
}
</style>
