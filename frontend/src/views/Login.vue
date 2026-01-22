<template>
  <div class="auth-page" :key="autoClearKey" autocomplete="off">
    <div class="glass-card">
      <div class="hero">
        <div class="hero-tag">智能健康管理</div>
        <div class="hero-title">欢迎回来</div>
        <div class="hero-sub">一站式记录、趋势与报告</div>
      </div>

      <div class="form-card">
        <div class="tab-row" role="tablist">
          <button class="tab" :class="{active: mode==='login'}" @click="switchMode('login')" role="tab">登录</button>
          <button class="tab" :class="{active: mode==='register'}" @click="switchMode('register')" role="tab">注册</button>
        </div>

        <div class="fields" v-if="mode==='register'">
          <label class="field">
            <span>手机号</span>
            <input v-model="phone" name="register-phone" autocomplete="off" placeholder="请输入手机号" />
          </label>
          <label class="field">
            <span>密码</span>
            <input type="password" v-model="password" name="register-password" autocomplete="new-password" placeholder="设置登录密码" />
          </label>
          <button class="primary" @click="register">提交注册</button>
        </div>

        <div class="fields" v-else>
          <label class="field">
            <span>手机号</span>
            <input v-model="phone" name="login-phone" autocomplete="off" placeholder="请输入手机号" />
          </label>
          <label class="field">
            <span>密码</span>
            <input type="password" v-model="password" name="login-password" autocomplete="new-password" placeholder="请输入密码" />
          </label>
          <button class="primary" @click="login">登录</button>
        </div>

        <div v-if="message" class="alert">{{message}}</div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import api from '../services/api'

const router = useRouter()
const mode = ref('login')
const phone = ref('')
const password = ref('')
const message = ref('')
const autoClearKey = ref(0)

function resetFields() {
  phone.value = ''
  password.value = ''
}

resetFields()

onMounted(() => {
  // 再次延迟清空，防止浏览器在初次渲染后自动回填
  setTimeout(() => {
    resetFields()
    autoClearKey.value++
  }, 50)
})

function switchMode(m) {
  mode.value = m
  password.value = ''
}

async function register() {
  message.value = ''
  if (!phone.value || !password.value) {
    message.value = '请填写手机号和密码'
    return
  }
  try {
    const payload = {
      phone: phone.value,
      password: password.value,
      isOwner: true
    }
    const res = await api.post('/api/auth/register', payload)
    const data = res.data || {}
    if (data.token) {
      localStorage.setItem('hc_token', data.token)
    }
    localStorage.setItem('hc_phone', phone.value)
    if (data.userId) {
      localStorage.setItem('hc_userId', data.userId)
    }
    // 注册后先完善档案
    router.push('/setup')
  } catch (err) {
    message.value = err?.response?.data || err.message || '注册失败'
  }
}

async function login() {
  message.value = ''
  if (!phone.value || !password.value) {
    message.value = '请输入手机号和密码'
    return
  }
  try {
    const res = await api.post('/api/auth/login', { phone: phone.value, password: password.value })
    const data = res.data || {}
    if (data.token) {
      localStorage.setItem('hc_token', data.token)
    }
    localStorage.setItem('hc_phone', phone.value)
    if (data.userId) {
      localStorage.setItem('hc_userId', data.userId)
    }
    if (data.needProfile) {
      router.push('/setup')
      return
    }
    router.push('/dashboard')
  } catch (err) {
    message.value = err?.response?.data || err.message || '登录失败'
  }
}
</script>

<style scoped>
.auth-page { min-height: 100vh; display:flex; align-items:center; justify-content:center; padding:32px;
  background: url('/background.jpg');
  background-size: cover;
  background-position: center;
  background-repeat: no-repeat;
}
.glass-card { width: 900px; max-width: 100%; display:grid; grid-template-columns: 1fr 1fr; gap:0; background:rgba(255,255,255,0.9); border:1px solid rgba(255,255,255,0.9); border-radius:20px; box-shadow:0 24px 80px rgba(15,23,42,0.14); overflow:hidden; backdrop-filter: blur(10px); }
.hero { padding:48px 42px; background:linear-gradient(150deg, #0f9f6e 0%, #10b981 55%, #0f9f6e 100%); color:#fff; position:relative; }
.hero::after { content:''; position:absolute; inset:18px; border:1px solid rgba(255,255,255,0.14); border-radius:16px; pointer-events:none; }
.hero-tag { display:inline-flex; align-items:center; gap:8px; padding:8px 12px; border-radius:12px; background:rgba(255,255,255,0.18); font-size:13px; letter-spacing:0.5px; }
.hero-title { margin-top:20px; font-size:32px; font-weight:800; letter-spacing:0.5px; }
.hero-sub { margin-top:12px; color:rgba(255,255,255,0.86); line-height:1.6; }
.form-card { padding:32px 28px; display:flex; flex-direction:column; gap:18px; background:rgba(255,255,255,0.96); }
.tab-row { display:flex; gap:0; background:#e2e8f0; padding:4px; border-radius:14px; }
.tab { flex:1; padding:10px 12px; border-radius:10px; border:none; background:transparent; cursor:pointer; font-weight:700; color:#475569; transition: all 0.2s ease; }
.tab.active { background:#10b981; color:#fff; box-shadow:0 10px 30px rgba(16,185,129,0.26); }
.tab:not(.active):hover { color:#0f9f6e; }
.fields { display:flex; flex-direction:column; gap:14px; }
.field { display:flex; flex-direction:column; gap:6px; font-size:14px; color:#0f172a; }
.field span { font-weight:600; }
.field input { padding:12px 14px; border-radius:12px; border:1px solid #cbd5e1; background:#f8fafc; transition: border 0.2s ease, box-shadow 0.2s ease; }
.field input:focus { outline:none; border-color:#0ea5e9; box-shadow:0 0 0 3px rgba(14,165,233,0.2); background:#fff; }
.primary { margin-top:4px; padding:12px 14px; border:none; border-radius:12px; background:linear-gradient(120deg, #0f9f6e, #10b981); color:#fff; font-weight:700; cursor:pointer; transition: transform 0.15s ease, box-shadow 0.2s ease; box-shadow:0 12px 30px rgba(16,185,129,0.32); }
.primary:hover { transform: translateY(-1px); box-shadow:0 16px 36px rgba(15,159,110,0.25); }
.primary:active { transform: translateY(0); box-shadow:0 10px 24px rgba(15,23,42,0.22); }
.alert { padding:12px 14px; border-radius:12px; background:rgba(220,38,38,0.08); color:#b91c1c; border:1px solid rgba(220,38,38,0.3); font-size:14px; }

@media (max-width: 860px) {
  .glass-card { grid-template-columns:1fr; }
  .hero { min-height: 160px; }
}

@media (max-width: 520px) {
  .auth-page { padding:16px; }
  .form-card { padding:24px 20px; }
  .hero { padding:32px 26px; }
}
</style>
