import { computed, ref } from 'vue'
import { changePassword as apiChangePassword, fetchMe, login as apiLogin } from '@/api/auth'
import { getAuthToken, setAuthToken } from '@/api/http'
import type { UserRead } from '@/types/api'

const currentUser = ref<UserRead | null>(null)
const authInitialized = ref(false)
let initPromise: Promise<void> | null = null

export function useAuth() {
  const isAuthenticated = computed(() => currentUser.value !== null)
  const isTeacher = computed(() => currentUser.value?.role === 'teacher')
  const mustChangePassword = computed(() => Boolean(currentUser.value?.must_change_password))

  async function ensureLoaded(): Promise<void> {
    if (authInitialized.value) return
    if (initPromise) return initPromise

    initPromise = (async () => {
      const token = getAuthToken()
      if (!token) {
        currentUser.value = null
        authInitialized.value = true
        return
      }
      try {
        currentUser.value = await fetchMe()
      } catch {
        setAuthToken(null)
        currentUser.value = null
      } finally {
        authInitialized.value = true
        initPromise = null
      }
    })()

    return initPromise
  }

  async function login(username: string, password: string): Promise<UserRead> {
    const res = await apiLogin(username, password)
    setAuthToken(res.access_token)
    currentUser.value = res.user
    authInitialized.value = true
    return res.user
  }

  async function changePassword(oldPassword: string, newPassword: string): Promise<UserRead> {
    const user = await apiChangePassword(oldPassword, newPassword)
    currentUser.value = user
    return user
  }

  function logout(): void {
    setAuthToken(null)
    currentUser.value = null
    authInitialized.value = true
  }

  return {
    currentUser,
    isAuthenticated,
    isTeacher,
    mustChangePassword,
    ensureLoaded,
    login,
    changePassword,
    logout,
  }
}
