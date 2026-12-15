import type { DownloadUrlResponse, PresignUploadResponse } from '@/types/api'
import { request } from './http'

export async function uploadFileToOss(
  purpose: 'syllabus' | 'timetable' | 'answer_image' | 'chat_image',
  file: File,
): Promise<PresignUploadResponse> {
  const presigned = await request<PresignUploadResponse>('/api/files/presign-upload', {
    method: 'POST',
    body: JSON.stringify({
      purpose,
      filename: file.name,
      size_bytes: file.size,
      content_type: file.type || null,
    }),
  })

  const putRes = await fetch(presigned.upload_url, {
    method: 'PUT',
    headers: presigned.required_headers,
    body: file,
  })
  if (!putRes.ok) {
    throw new Error(`上传至 OSS 失败 (${putRes.status})`)
  }
  return presigned
}

export const getFileDownloadUrl = (fileId: string) =>
  request<DownloadUrlResponse>(`/api/files/${fileId}/download-url`)
