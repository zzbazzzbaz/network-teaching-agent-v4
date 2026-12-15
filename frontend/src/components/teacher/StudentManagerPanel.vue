<script setup lang="ts">
import { RotateCcw, UserPlus } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import {
  importStudents,
  listStudents,
  resetStudentPassword,
  updateStudentStatus,
} from '@/api/analytics'
import type { UserRead } from '@/types/api'

const students = ref<UserRead[]>([])
const loading = ref(false)
const batchText = ref('')
const importing = ref(false)
const notice = ref('')
const errorMsg = ref('')

async function load() {
  loading.value = true
  errorMsg.value = ''
  try {
    students.value = await listStudents()
  } catch (e) {
    errorMsg.value = e instanceof Error ? e.message : '加载学生名单失败'
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  void load()
})

defineExpose({ reload: load })

async function handleImport() {
  const lines = batchText.value
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean)
  const items: Array<{ username: string; display_name: string }> = []
  for (const line of lines) {
    const parts = line.split(/[,\t，\s]+/).filter(Boolean)
    if (parts.length >= 2) {
      items.push({ username: parts[0], display_name: parts.slice(1).join(' ') })
    }
  }
  if (items.length === 0) {
    errorMsg.value = '请按“学号, 姓名”格式粘贴，每行一名学生'
    return
  }

  importing.value = true
  errorMsg.value = ''
  notice.value = ''
  try {
    const res = await importStudents(items)
    notice.value = `成功创建 ${res.created_count} 个账号（初始密码：${res.default_password}），跳过已存在 ${res.skipped_usernames.length} 个。`
    batchText.value = ''
    await load()
  } catch (e) {
    errorMsg.value = e instanceof Error ? e.message : '批量导入失败'
  } finally {
    importing.value = false
  }
}

async function handleReset(student: UserRead) {
  notice.value = ''
  errorMsg.value = ''
  try {
    const res = await resetStudentPassword(student.id)
    notice.value = `已重置 ${res.username} 密码为：${res.default_password}`
    await load()
  } catch (e) {
    errorMsg.value = e instanceof Error ? e.message : '重置失败'
  }
}

async function handleToggle(student: UserRead) {
  notice.value = ''
  errorMsg.value = ''
  try {
    await updateStudentStatus(student.id, !student.is_active)
    await load()
  } catch (e) {
    errorMsg.value = e instanceof Error ? e.message : '状态切换失败'
  }
}
</script>

<template>
  <div class="students-wrap">
    <div class="card import-box">
      <h4>批量创建学生账号</h4>
      <p class="hint">
        支持直接从 Excel 复制“学号 姓名”或用逗号分隔粘贴，每行一位学生；首次登录强制改密。
      </p>
      <textarea
        v-model="batchText"
        class="textarea"
        rows="4"
        placeholder="202401001, 张三&#10;202401002, 李四"
      />
      <div class="import-actions">
        <button
          type="button"
          class="btn btn-primary btn-sm"
          :disabled="importing"
          @click="handleImport"
        >
          <UserPlus :size="14" />
          {{ importing ? '导入中...' : '批量导入' }}
        </button>
      </div>
      <div v-if="notice" class="notice-ok">{{ notice }}</div>
      <div v-if="errorMsg" class="notice-err">{{ errorMsg }}</div>
    </div>

    <div class="card table-box">
      <h4>已登记学生（{{ students.length }} 人）</h4>
      <div v-if="loading" class="muted">加载中...</div>
      <table v-else class="student-table">
        <thead>
          <tr>
            <th>学号</th>
            <th>姓名</th>
            <th>账号状态</th>
            <th>改密状态</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="s in students" :key="s.id">
            <td>{{ s.username }}</td>
            <td>{{ s.display_name }}</td>
            <td>
              <span class="badge" :class="s.is_active ? 'badge-success' : 'badge-danger'">
                {{ s.is_active ? '启用' : '停用' }}
              </span>
            </td>
            <td>{{ s.must_change_password ? '待首次改密' : '已激活' }}</td>
            <td class="ops">
              <button type="button" class="btn btn-sm" @click="handleReset(s)">
                <RotateCcw :size="13" />
                重置密码
              </button>
              <button type="button" class="btn btn-sm" @click="handleToggle(s)">
                {{ s.is_active ? '停用' : '启用' }}
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.students-wrap {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.import-box,
.table-box {
  padding: 14px 16px;
}

.import-box h4,
.table-box h4 {
  margin: 0 0 8px;
}

.hint {
  font-size: 13px;
  color: var(--text-muted);
  margin: 0 0 8px;
}

.import-actions {
  margin-top: 8px;
}

.notice-ok {
  margin-top: 8px;
  padding: 8px 12px;
  border-radius: var(--radius-sm);
  background: var(--success-bg);
  color: var(--success-text);
  font-size: 13px;
}

.notice-err {
  margin-top: 8px;
  padding: 8px 12px;
  border-radius: var(--radius-sm);
  background: var(--danger-bg);
  color: var(--danger-text);
  font-size: 13px;
}

.student-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

.student-table th,
.student-table td {
  padding: 8px 10px;
  border-bottom: 1px solid var(--border-subtle);
  text-align: left;
}

.ops {
  display: flex;
  gap: 6px;
}

.muted {
  color: var(--text-muted);
}
</style>
