import type { LoginResponse, UserRead } from '@/types/api'
import { request } from './http'

export const login = (username: string, password: string) =>
  request<LoginResponse>('/api/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  })

export const fetchMe = () => request<UserRead>('/api/auth/me')

export const changePassword = (oldPassword: string, newPassword: string) =>
  request<UserRead>('/api/auth/change-password', {
    method: 'POST',
    body: JSON.stringify({ old_password: oldPassword, new_password: newPassword }),
  })
