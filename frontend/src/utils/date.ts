const WEEKDAY_NAMES = ['', '周一', '周二', '周三', '周四', '周五', '周六', '周日']

export function formatWeekday(weekday: number): string {
  return WEEKDAY_NAMES[weekday] || `周${weekday}`
}

export function formatPeriod(code: string): string {
  if (code.length === 4) {
    return `第 ${Number(code.slice(0, 2))}-${Number(code.slice(2))} 节`
  }
  return code
}

export function formatRatePercent(rate: number | null | undefined): string {
  if (rate == null || Number.isNaN(rate)) return '0%'
  return `${Math.round(rate * 100)}%`
}
