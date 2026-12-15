import type { TextbookChapter, TextbookSearchHit, TextbookSectionDetail } from '@/types/api'
import { request } from './http'

export const fetchTextbookToc = () => request<TextbookChapter[]>('/api/textbook/toc')

export const fetchTextbookSection = (sectionId: string) => {
  const encoded = sectionId.split('/').map(encodeURIComponent).join('/')
  return request<TextbookSectionDetail>(`/api/textbook/sections/${encoded}`)
}

export const searchTextbook = (query: string) =>
  request<TextbookSearchHit[]>(`/api/textbook/search?q=${encodeURIComponent(query)}`)
