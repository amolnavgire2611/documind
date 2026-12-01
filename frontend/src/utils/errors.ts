// Author: Amol Navgire
import axios from 'axios'

export function errorMessage(error: unknown, fallback: string) {
  if (axios.isAxiosError<{ detail?: unknown }>(error)) {
    const detail = error.response?.data?.detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) {
      const messages = detail.flatMap((item) => {
        if (typeof item !== 'object' || item === null || !('msg' in item)) return []
        return typeof item.msg === 'string' ? [item.msg] : []
      })
      if (messages.length) return messages.join('. ')
    }
  }
  return error instanceof Error ? error.message : fallback
}
