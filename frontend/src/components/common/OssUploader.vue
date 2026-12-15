<script setup lang="ts">
import { Paperclip } from 'lucide-vue-next'
import { ref } from 'vue'
import { uploadFileToOss } from '@/api/files'

export interface UploadedItem {
  fileId: string
  filename: string
  purpose: string
}

const props = withDefaults(
  defineProps<{
    purpose: 'syllabus' | 'timetable' | 'answer_image' | 'chat_image'
    accept?: string
    label?: string
    disabled?: boolean
  }>(),
  {
    accept: '*/*',
    label: '上传文件',
    disabled: false,
  },
)

const emit = defineEmits<{
  uploaded: [item: UploadedItem]
  error: [message: string]
}>()

const uploading = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)

function triggerPick() {
  fileInput.value?.click()
}

async function onFileChange(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return

  uploading.value = true
  try {
    const res = await uploadFileToOss(props.purpose, file)
    emit('uploaded', {
      fileId: res.file_id,
      filename: file.name,
      purpose: props.purpose,
    })
  } catch (e) {
    emit('error', e instanceof Error ? e.message : '上传失败')
  } finally {
    uploading.value = false
  }
}
</script>

<template>
  <span class="uploader-inline">
    <input
      ref="fileInput"
      type="file"
      :accept="accept"
      class="hidden-input"
      @change="onFileChange"
    />
    <button type="button" class="btn btn-sm" :disabled="disabled || uploading" @click="triggerPick">
      <Paperclip :size="14" />
      {{ uploading ? '上传中...' : label }}
    </button>
  </span>
</template>

<style scoped>
.uploader-inline {
  display: inline-flex;
}

.hidden-input {
  display: none;
}
</style>
