<template>
  <div style="max-width:600px;margin:32px auto;padding:20px;border:1px solid #eee;border-radius:8px">
    <div style="display:flex;justify-content:space-between;align-items:center">
      <h2>户主建档</h2>
      <button @click="goDashboard">返回仪表盘</button>
    </div>
    <div style="margin-bottom:8px"><label>姓名：</label><input v-model="name" autocomplete="name" /></div>
    <div style="margin-bottom:8px"><label>手机号：</label><input v-model="phone" autocomplete="tel" disabled /></div>
    <div style="margin-bottom:8px"><label>出生日期：</label><input type="date" v-model="birthDate" /></div>
    <div style="margin-bottom:8px"><label>年龄：</label><input v-model.number="age" type="number" /></div>
    <div style="margin-bottom:8px"><label>血型：</label>
      <select v-model="bloodType">
        <option value="">请选择</option>
        <option>A</option>
        <option>B</option>
        <option>AB</option>
        <option>O</option>
      </select>
    </div>
    <div style="margin-bottom:8px"><label>身高（cm）：</label><input v-model.number="height" type="number" /></div>
    <div style="margin-bottom:8px"><label>体重（kg）：</label><input v-model.number="weight" type="number" /></div>
    <div style="margin-bottom:8px"><label>过敏史：</label><input v-model="allergies" placeholder="如：花粉/药物" /></div>
    <div style="margin-bottom:8px"><label>既往重大疾病史：</label><input v-model="majorIllnessHistory" placeholder="如：糖尿病、心脏病" /></div>
    <div style="margin-top:12px">
      <button @click="submit">提交并进入主页面</button>
    </div>
    <div v-if="message" style="color:crimson;margin-top:12px">{{message}}</div>
  </div>
</template>

<script setup>
import { ref, onMounted, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import api from '../services/api'

const router = useRouter()
const route = useRoute()
const phone = ref(route.query.phone || localStorage.getItem('hc_phone') || '')
const name = ref('')
const birthDate = ref('')
const age = ref(null)
const bloodType = ref('')
const height = ref(null)
const weight = ref(null)
const allergies = ref('')
const majorIllnessHistory = ref('')
const message = ref('')

function calcAge(dateStr) {
  if (!dateStr) return null
  const dob = new Date(dateStr)
  if (isNaN(dob.getTime())) return null
  const today = new Date()
  let years = today.getFullYear() - dob.getFullYear()
  const m = today.getMonth() - dob.getMonth()
  if (m < 0 || (m === 0 && today.getDate() < dob.getDate())) {
    years--
  }
  return years >= 0 ? years : null
}

onMounted(() => {
  // 没 token 直接回登录
  const token = localStorage.getItem('hc_token')
  if (!token) router.push('/');
})

watch(birthDate, (v) => {
  const computedAge = calcAge(v)
  if (computedAge !== null) age.value = computedAge
})

async function submit() {
  message.value = ''
  if (!phone.value || !name.value) { message.value = '请填写姓名和手机号'; return }
  try {
    const payload = {
      name: name.value,
      birthDate: birthDate.value,
      age: age.value,
      bloodType: bloodType.value,
      height: height.value,
      weight: weight.value,
      allergies: allergies.value,
      majorIllnessHistory: majorIllnessHistory.value
    }
    await api.post('/api/users/setup-owner', payload)
    router.push('/dashboard')
  } catch (err) {
    message.value = err?.response?.data || err.message || '提交失败'
  }
}

function goDashboard(){
  router.push('/dashboard')
}
</script>
