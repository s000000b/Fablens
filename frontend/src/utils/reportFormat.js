// 사례 게시판 공통 표기 (WBS 3.7)
export const PATTERNS = ['Center', 'Donut', 'Edge-Loc', 'Edge-Ring', 'Loc', 'Near-full', 'Random', 'Scratch', 'none']

// 8D 형식 섹션 (기획서 1.4 FR-14)
export const SECTIONS = [
  { key: 'symptom', label: '현상', hint: '어떤 불량이 언제, 어디서, 얼마나 발생했나요?' },
  { key: 'analysis', label: '분석', hint: '어떤 데이터를 보고 무엇을 확인했나요?' },
  { key: 'root_cause', label: '추정 원인', hint: '가장 의심되는 원인과 그 근거' },
  { key: 'action', label: '조치', hint: '어떤 조치를 했거나 할 예정인가요?' },
  { key: 'result', label: '결과', hint: '조치 후 수율·불량 변화' },
]

export function formatDate(value) {
  if (!value) return ''
  return new Date(value).toLocaleString('ko-KR', { dateStyle: 'medium', timeStyle: 'short' })
}

export function authorName(author) {
  return author?.nickname || author?.username || '알 수 없음'
}

const fieldNames = {
  title: '제목', wafer: '연결 웨이퍼', failure_type: '불량 패턴', process_step: '의심 공정',
  symptom: '현상', analysis: '분석', root_cause: '추정 원인', action: '조치', result: '결과',
  content: '댓글', memo: '메모', sections: '본문', mode: '모드',
}

export function apiError(error, fallback) {
  const data = error?.response?.data
  if (error?.response?.status === 429) return '오늘 사용할 수 있는 AI 호출 횟수를 모두 사용했습니다.'
  if (typeof data?.detail === 'string') return data.detail
  if (data && typeof data === 'object') {
    const messages = Object.entries(data).flatMap(([field, values]) => {
      const list = Array.isArray(values) ? values : [values]
      const text = list.filter((v) => typeof v === 'string').join(' ')
      if (!text) return []
      return fieldNames[field] ? [`${fieldNames[field]} · ${text}`] : [text]
    })
    if (messages.length) return messages.join(' ')
  }
  return fallback
}
