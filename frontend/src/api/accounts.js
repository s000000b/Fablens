export function profileFields(user = {}) {
  return {
    nickname: user.nickname ?? '', bio: user.bio ?? '', avatar: user.avatar ?? 'Center',
    avatar_image: user.avatar_image ?? '',
    affiliation_type: user.affiliation_type ?? '', affiliation: user.affiliation ?? '',
    role: user.role ?? '', experience: user.experience ?? '',
    show_affiliation: !!user.show_affiliation, show_experience: !!user.show_experience,
    show_interests: !!user.show_interests,
    interest_steps: [...(user.interest_steps ?? [])],
    interest_patterns: [...(user.interest_patterns ?? [])],
  }
}

export function accountApi(api) {
  return {
    options: (signal) => api.get('/accounts/profile-options/', { signal, skipAuth: true }),
    activity: (username, tab, page, signal) => {
      const published = tab === 'published'
      const path = published ? `/users/${encodeURIComponent(username)}/reports/` : `/accounts/me/bookmarks/${tab}/`
      return api.get(path, { params: { page }, signal, skipAuth: published })
    },
    login: (credentials) => api.post('/accounts/token/', credentials, { skipAuth: true }),
    signup: (details) => api.post('/accounts/signup/', details, { skipAuth: true }),
    me: (signal) => api.get('/accounts/me/', { signal }),
    updateProfile: (details, signal) => api.patch('/accounts/me/', details, { signal }),
    profile: (username, signal) => api.get(`/users/${encodeURIComponent(username)}/`, {
      signal,
      skipAuth: true,
    }),
    steps: (signal) => api.get('/process-steps/', { signal, skipAuth: true }),
    logout: () => api.post('/accounts/logout/', null, { useCurrentRefresh: true }),
  }
}

const fieldNames = {
  username: '아이디',
  nickname: '닉네임',
  password: '비밀번호',
  bio: '소개',
  interest_steps: '관심 공정',
  interest_patterns: '관심 패턴',
  affiliation: '소속명',
  affiliation_type: '소속 유형',
  role: '직무',
  experience: '경력',
  avatar: '아바타',
  avatar_image: '프로필 사진',
}

export function accountError(error, fallback) {
  const data = error.response?.data
  if (typeof data?.detail === 'string') return data.detail
  if (data && typeof data === 'object') {
    const messages = Object.entries(data).flatMap(([field, values]) => {
      if (!Array.isArray(values)) return []
      const text = values.filter((value) => typeof value === 'string').join(' ')
      if (!text) return []
      return fieldNames[field] ? [`${fieldNames[field]} · ${text}`] : [text]
    })
    if (messages.length) return messages.join(' ')
  }
  return fallback
}
