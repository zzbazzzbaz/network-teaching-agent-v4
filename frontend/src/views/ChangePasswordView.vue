<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuth } from '@/composables/useAuth'

const router = useRouter()
const { currentUser, mustChangePassword, changePassword } = useAuth()

const oldPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const saving = ref(false)
const errorMsg = ref('')

async function handleSubmit() {
  if (newPassword.value.length < 6) {
    errorMsg.value = '新密码至少需要 6 位字符'
    return
  }
  if (newPassword.value !== confirmPassword.value) {
    errorMsg.value = '两次输入的新密码不一致'
    return
  }
  saving.value = true
  errorMsg.value = ''
  try {
    const user = await changePassword(oldPassword.value, newPassword.value)
    if (user.role === 'teacher') {
      await router.push({ name: 'teacher-workbench' })
    } else {
      await router.push({ name: 'student-home' })
    }
  } catch (e) {
    errorMsg.value = e instanceof Error ? e.message : '修改密码失败'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="pwd-page">
    <form class="pwd-card card" @submit.prevent="handleSubmit">
      <h2>{{ mustChangePassword ? '首次登录需修改初始密码' : '修改登录密码' }}</h2>
      <p class="sub">当前账号：{{ currentUser?.display_name }}（{{ currentUser?.username }}）</p>

      <label class="field">
        <span>原密码</span>
        <input v-model="oldPassword" type="password" class="input" required />
      </label>

      <label class="field">
        <span>新密码（不少于 6 位）</span>
        <input v-model="newPassword" type="password" class="input" required />
      </label>

      <label class="field">
        <span>确认新密码</span>
        <input v-model="confirmPassword" type="password" class="input" required />
      </label>

      <div v-if="errorMsg" class="err-box">{{ errorMsg }}</div>

      <button type="submit" class="btn btn-primary" :disabled="saving">
        {{ saving ? '提交中...' : '确认修改' }}
      </button>
    </form>
  </div>
</template>

<style scoped>
.pwd-page {
  padding: 40px 16px;
  display: flex;
  justify-content: center;
}

.pwd-card {
  width: 100%;
  max-width: 420px;
  padding: 24px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.pwd-card h2 {
  margin: 0;
  font-size: 18px;
}

.sub {
  margin: 0;
  font-size: 13px;
  color: var(--text-muted);
}

.field {
  display: flex;
  flex-direction: column;
  gap: 5px;
  font-size: 13px;
}

.err-box {
  padding: 8px 10px;
  border-radius: var(--radius-sm);
  background: var(--danger-bg);
  color: var(--danger-text);
  font-size: 13px;
}
</style>
