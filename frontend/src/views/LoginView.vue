<script setup lang="ts">
import { BookOpen, Lock, User } from 'lucide-vue-next'
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuth } from '@/composables/useAuth'

const router = useRouter()
const { login } = useAuth()

const username = ref('')
const password = ref('')
const loading = ref(false)
const errorMsg = ref('')

async function handleSubmit() {
  if (!username.value.trim() || !password.value) return
  loading.value = true
  errorMsg.value = ''
  try {
    const user = await login(username.value.trim(), password.value)
    if (user.must_change_password) {
      await router.push({ name: 'change-password' })
    } else if (user.role === 'teacher') {
      await router.push({ name: 'teacher-workbench' })
    } else {
      await router.push({ name: 'student-home' })
    }
  } catch (e) {
    errorMsg.value = e instanceof Error ? e.message : '登录失败'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-page">
    <form class="login-card card" @submit.prevent="handleSubmit">
      <div class="login-brand">
        <BookOpen :size="26" />
        <h1>计算机网络原理智能教学平台</h1>
      </div>
      <p class="login-desc">账号由任课教师统一创建，不开放自助注册</p>

      <label class="field">
        <span><User :size="14" /> 教师账号 / 学生学号</span>
        <input
          v-model="username"
          type="text"
          class="input"
          placeholder="如 teacher 或学号"
          required
        />
      </label>

      <label class="field">
        <span><Lock :size="14" /> 登录密码</span>
        <input v-model="password" type="password" class="input" placeholder="请输入密码" required />
      </label>

      <div v-if="errorMsg" class="err-box">{{ errorMsg }}</div>

      <button type="submit" class="btn btn-primary submit-btn" :disabled="loading">
        {{ loading ? '登录中...' : '登录系统' }}
      </button>
    </form>
  </div>
</template>

<style scoped>
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
}

.login-card {
  width: 100%;
  max-width: 400px;
  padding: 28px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.login-brand {
  display: flex;
  align-items: center;
  gap: 10px;
  color: var(--brand-primary);
}

.login-brand h1 {
  margin: 0;
  font-size: 19px;
}

.login-desc {
  margin: 0;
  font-size: 13px;
  color: var(--text-muted);
}

.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 13px;
  color: var(--text-secondary);
}

.field span {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.err-box {
  padding: 8px 10px;
  border-radius: var(--radius-sm);
  background: var(--danger-bg);
  color: var(--danger-text);
  font-size: 13px;
}

.submit-btn {
  width: 100%;
  padding: 10px;
}
</style>
