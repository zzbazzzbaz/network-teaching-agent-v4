import { createRouter, createWebHistory } from 'vue-router'
import { useAuth } from '@/composables/useAuth'
import ChangePasswordView from '@/views/ChangePasswordView.vue'
import FreeChatView from '@/views/FreeChatView.vue'
import LoginView from '@/views/LoginView.vue'
import MistakeBookView from '@/views/MistakeBookView.vue'
import StudentHomeView from '@/views/StudentHomeView.vue'
import TaskAttemptView from '@/views/TaskAttemptView.vue'
import TeacherWorkbenchView from '@/views/TeacherWorkbenchView.vue'
import TextbookView from '@/views/TextbookView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', name: 'login', component: LoginView, meta: { public: true } },
    { path: '/change-password', name: 'change-password', component: ChangePasswordView },
    {
      path: '/teacher',
      name: 'teacher-workbench',
      component: TeacherWorkbenchView,
      meta: { role: 'teacher' },
    },
    {
      path: '/student',
      name: 'student-home',
      component: StudentHomeView,
      meta: { role: 'student' },
    },
    {
      path: '/student/tasks/:taskId',
      name: 'student-task',
      component: TaskAttemptView,
      meta: { role: 'student' },
    },
    {
      path: '/student/textbook',
      name: 'student-textbook',
      component: TextbookView,
      meta: { role: 'student' },
    },
    {
      path: '/student/mistakes',
      name: 'student-mistakes',
      component: MistakeBookView,
      meta: { role: 'student' },
    },
    {
      path: '/student/chat',
      name: 'student-chat',
      component: FreeChatView,
      meta: { role: 'student' },
    },
    { path: '/:pathMatch(.*)*', redirect: '/login' },
  ],
})

router.beforeEach(async (to) => {
  const { ensureLoaded, currentUser } = useAuth()
  await ensureLoaded()
  const user = currentUser.value

  if (to.meta.public) {
    if (!user) return true
    if (user.must_change_password) return { name: 'change-password' }
    return user.role === 'teacher' ? { name: 'teacher-workbench' } : { name: 'student-home' }
  }

  if (!user) return { name: 'login' }

  if (user.must_change_password && to.name !== 'change-password') {
    return { name: 'change-password' }
  }

  const requiredRole = to.meta.role as string | undefined
  if (requiredRole && user.role !== requiredRole) {
    return user.role === 'teacher' ? { name: 'teacher-workbench' } : { name: 'student-home' }
  }
  return true
})

export default router
