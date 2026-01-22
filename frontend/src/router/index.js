import { createRouter, createWebHistory } from 'vue-router'
import Login from '../views/Login.vue'
import Dashboard from '../views/Dashboard.vue'
import SetupProfile from '../views/SetupProfile.vue'
import Record from '../views/Record.vue'
import History from '../views/History.vue'
import Users from '../views/Users.vue'
import Report from '../views/Report.vue'

const routes = [
  { path: '/', component: Login },
  { path: '/dashboard', component: Dashboard }
  ,{ path: '/setup', component: SetupProfile }
  ,{ path: '/record', component: Record }
  ,{ path: '/history', component: History }
  ,{ path: '/users', component: Users }
  ,{ path: '/report', component: Report }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

export default router
