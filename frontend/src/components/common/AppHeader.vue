<script setup lang="ts">
import { BookOpen, KeyRound, LogOut } from 'lucide-vue-next'
import { useRouter } from 'vue-router'
import { useAuth } from '@/composables/useAuth'

const router = useRouter()
const { currentUser, isTeacher, logout } = useAuth()

function handleLogout() {
  logout()
  void router.push({ name: 'login' })
}
</script>

<template>
  <header class="app-header">
    <div class="header-left">
      <div class="brand-mark">
        <BookOpen :size="18" />
        <span>计算机网络原理 · 智能教学 V4</span>
      </div>
      <nav v-if="currentUser && !currentUser.must_change_password && !isTeacher" class="nav-links">
        <RouterLink to="/student" active-class="active-link" exact-active-class="active-link">
          本周任务中心
        </RouterLink>
        <RouterLink to="/student/textbook" active-class="active-link">教材精读</RouterLink>
        <RouterLink to="/student/mistakes" active-class="active-link">错题本</RouterLink>
        <RouterLink to="/student/chat" active-class="active-link">自由答疑</RouterLink>
      </nav>
    </div>

    <div v-if="currentUser" class="header-right">
      <span class="user-tag">
        {{ currentUser.display_name }}（{{ isTeacher ? '教师' : currentUser.username }}）
      </span>
      <RouterLink to="/change-password" class="btn btn-sm">
        <KeyRound :size="14" />
        修改密码
      </RouterLink>
      <button type="button" class="btn btn-sm" @click="handleLogout">
        <LogOut :size="14" />
        退出
      </button>
    </div>
  </header>
</template>

<style scoped>
.app-header {
  height: 56px;
  padding: 0 20px;
  background: var(--bg-surface);
  border-bottom: 1px solid var(--border-subtle);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 24px;
}

.brand-mark {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 700;
  font-size: 15px;
  color: var(--brand-primary);
}

.nav-links {
  display: flex;
  align-items: center;
  gap: 8px;
}

.nav-links a {
  padding: 6px 12px;
  border-radius: var(--radius-sm);
  color: var(--text-secondary);
  font-size: 14px;
  font-weight: 500;
}

.nav-links a:hover {
  background: var(--bg-subtle);
}

.nav-links .active-link {
  background: var(--brand-soft);
  color: var(--brand-primary);
}

.header-right {
  display: flex;
  align-items: center;
  gap: 10px;
}

.user-tag {
  font-size: 13px;
  color: var(--text-secondary);
}
</style>
