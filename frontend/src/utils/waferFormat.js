const number = new Intl.NumberFormat('ko-KR')
const percentage = new Intl.NumberFormat('ko-KR', {
  style: 'percent',
  maximumFractionDigits: 2,
})

export const formatCount = (value) => Number.isFinite(value) ? number.format(value) : '—'
export const formatYield = (value) => Number.isFinite(value) ? percentage.format(value) : '—'
export const formatPattern = (value) => value === 'none' ? '패턴 없음' : value || '—'
