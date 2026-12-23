<script setup>
import { computed, nextTick, ref } from 'vue'
import { groups } from '../utils/glossary.js'

const screens = [
  ['/dashboard', '수율 대시보드', '평균 수율과 로트별 웨이퍼 수를 함께 보며 먼저 살펴볼 로트를 고르세요.'],
  ['/wafers', '웨이퍼 분석', '불량이 중심에 모였는지, 가장자리를 따라 이어지는지 확인하고 유사 웨이퍼와 비교하세요.'],
  ['/analytics/secom', '공정 분석', '로그인 후 관리 한계를 벗어난 측정값과 해당 샘플의 검사 결과를 대조하세요.'],
  ['/reports', '사례 게시판', '비슷한 패턴을 검색해 다른 사람이 어떤 원인을 의심했고 무엇을 점검했는지 살펴보세요.'],
]
const selected = ref(null)
const dialog = ref(null)

async function showTerm(term) {
  selected.value = term
  await nextTick()
  dialog.value.showModal()
  dialog.value.scrollTop = 0
}
const query = ref('')
const category = ref('전체')
const normalize = value => value.toLowerCase().replace(/[\s-]/g, '')
const results = computed(() => {
  const keyword = normalize(query.value)
  const matches = value => normalize(value).includes(keyword)
  const terms = Object.entries(groups)
    .filter(([name]) => category.value === '전체' || category.value === name)
    .flatMap(([group, entries]) => entries.map(term => ({ ...term, group })))
  if (!keyword) return terms
  return terms
    .filter(({ title, definition, purpose, example }) => [title, definition, purpose, example].some(matches))
    .sort((a, b) => Number(matches(b.title)) - Number(matches(a.title)))
})
</script>

<template>
  <div class="guide">
    <header class="overview">
      <h1>FabLens 이용 가이드</h1>
      <p class="headline">수율이 낮은 이유를<br>어디서부터 살펴볼까요?</p>
      <p>FabLens는 반도체 공정을 배우는 학생과 수율·품질 담당자가 검사 데이터를 읽고 다음 점검 항목을 정할 수 있도록 돕습니다.</p>
      <p>수율이 같은 두 웨이퍼도 하나는 중심에, 다른 하나는 가장자리에 불량이 몰릴 수 있습니다. 수율과 불량 위치를 함께 보고, 비슷한 사례를 찾아 원인에 대한 가설을 세워 보세요.</p>
    </header>
    <h2>누가 어떻게 활용할 수 있나요?</h2>
    <dl class="audience">
      <div>
        <dt>반도체 전공생·취업 준비생</dt>
        <dd>웨이퍼 맵을 읽는 법을 익혀 보세요. 웨이퍼 분석에서 Center와 Edge-Ring을 각각 선택하고, 불량이 집중된 위치를 용어 사전의 설명과 비교해 보세요.</dd>
      </div>
      <div>
        <dt>수율·품질 담당자</dt>
        <dd>먼저 점검할 로트를 고를 때 평균 수율과 웨이퍼 수를 함께 보세요. 해당 로트에서 한 장만 수율이 낮은지, 여러 장에 비슷한 불량이 반복되는지 확인하세요.</dd>
      </div>
      <div>
        <dt>공정 엔지니어·데이터 분석가</dt>
        <dd>공정 변수의 변화가 검사 결과와 함께 나타나는지 살펴보세요. SECOM 관리도에서 관리 한계를 벗어난 샘플 중 검사에 통과한 사례도 찾아보면 이탈과 불합격을 구분할 수 있습니다.</dd>
      </div>
    </dl>
    <p class="note">AI가 제시한 원인은 검토할 가설입니다. 예를 들어 가장자리 불량이 반복된다면 같은 장비를 거친 웨이퍼인지 실제 공정 이력과 대조해 보세요.</p>
    <h2>무엇을 확인하고 싶으세요?</h2>
    <div class="screens">
      <RouterLink v-for="[path, title, hint] in screens" :key="path" :to="path">
        <strong>{{ title }} <span aria-hidden="true">↗</span></strong>
        {{ hint }}
      </RouterLink>
    </div>
    <p>공정 분석은 별도의 SECOM 데이터를 사용합니다. 웨이퍼 번호와 공정 샘플 번호는 서로 연결되지 않습니다.</p>
    <h2>반도체 용어 사전</h2>
    <input v-model="query" type="search" aria-label="용어와 설명 검색" placeholder="용어나 설명 검색 (예: 수율, Edge-Ring, CMP)" />
    <div class="filters">
      <button v-for="name in ['전체', ...Object.keys(groups)]" :key="name" :aria-pressed="category === name" @click="category = name">{{ name }}</button>
    </div>
    <p role="status">{{ results.length ? `용어 ${results.length}개` : '검색 결과가 없습니다. 다른 용어나 분류를 선택해 보세요.' }}</p>
    <div class="term-grid">
      <button v-for="term in results" :key="term.title" class="term" aria-haspopup="dialog" @click="showTerm(term)">
        <span class="group">{{ term.group }}</span>
        <strong>{{ term.title }}</strong>
        <span>{{ term.definition }}</span>
        <span class="more">자세히 보기　→</span>
      </button>
    </div>
    <dialog ref="dialog" aria-labelledby="term-title">
      <template v-if="selected">
        <div class="dialog-top">
          <span class="group">{{ selected.group }}</span>
          <button autofocus aria-label="닫기" @click="dialog.close()">×</button>
        </div>
        <h2 id="term-title">{{ selected.title }}</h2>
        <p>{{ selected.definition }}</p>
        <h3>어디에 쓰나요?</h3>
        <p>{{ selected.purpose }}</p>
        <section class="example">
          <h3>활용 예시</h3>
          <p>{{ selected.example }}</p>
        </section>
        <RouterLink v-if="selected.pattern" :to="{ name: 'wafers', query: { failure_type: selected.pattern } }">해당 패턴의 웨이퍼 보기 →</RouterLink>
      </template>
    </dialog>
    <a href="https://www.asml.com/en/technology/all-about-microchips/how-microchips-are-made">ASML 반도체 제조 공정 안내</a>
    <p>참고 자료　<a href="https://archive.ics.uci.edu/dataset/179/secom">UCI SECOM</a> · <a href="https://www.itl.nist.gov/div898/handbook/pmc/section3/pmc31.htm">NIST 관리도 설명</a></p>
  </div>
</template>

<style scoped>
.guide { line-height: 1.65; word-break: keep-all; overflow-wrap: anywhere; }
.term-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,19rem),1fr)); gap:1rem; margin-bottom:2rem; }
.term-grid .term { display:flex; flex-direction:column; align-items:start; text-align:left; padding:1.3rem; border-radius:.85rem; color:var(--subtle); word-break:keep-all; }
.term:hover, .term:focus-visible { border-color:var(--accent); box-shadow:0 4px 16px #02071512; }
.group { color:var(--accent); font-size:.82rem; font-weight:700; background:var(--tint); padding:.2rem .65rem; border-radius:1rem; }
.term strong { margin-top:.85rem; font-size:1.2rem; }
.more { margin-top:auto; padding-top:1rem; color:var(--accent); font-weight:650; font-size:.9rem; }
:global(body:has(.guide dialog[open])) { overflow:hidden; }
dialog { width:min(36rem,92vw); max-height:85dvh; padding:clamp(1.1rem,4vw,2rem); border:1px solid var(--line); border-radius:1rem; color:var(--text); background:var(--surface); overscroll-behavior:contain; }
dialog::backdrop { background:#020715aa; }
.dialog-top { display:flex; align-items:center; justify-content:space-between; }
.dialog-top button { padding:0; width:2.6rem; height:2.6rem; font-size:1.5rem; }
dialog h2 { margin:.7rem 0; }
dialog h3 { font-size:1.05rem; margin:0; }
dialog p { margin:.4rem 0 1.4rem; }
.example { padding:1rem; border-radius:.6rem; background:var(--page); }
.example p { margin-bottom:0; }
dialog a { display:inline-block; margin-top:1rem; }
h2 { margin: 2.5rem 0 1rem; font-size: 1.5rem; }
p, dd, .screens a { color: var(--subtle); }
.overview {
  padding: clamp(1.4rem, 4vw, 3.5rem);
  border-radius: 1rem;
  background: linear-gradient(90deg, #071127 42%, #071127db 54%, transparent 81%),
    url('./guide-wafer.svg') right -3rem center / 54% auto no-repeat,
    radial-gradient(circle at 78% 50%, #344e80, #071127 58%);
}
.overview h1 { color: #f4f1de; font-size: 1rem; letter-spacing: .04em; margin: 0; }
.overview p { max-width: 55%; margin: 1rem 0 0; color: #d8e2f5; }
.overview .headline { font-size: clamp(1.6rem, 3.5vw, 2.8rem); font-weight: 750; line-height: 1.25; letter-spacing: -.04em; color: white; }
.audience dt { color: var(--accent); }
.note { padding: 1rem 1.25rem; border-left: 3px solid var(--accent); background: var(--surface); }
@media (max-width: 800px) {
  .overview { background-size: cover, 22rem auto, cover; background-position: center, right -8rem top -4rem, center; background-image: linear-gradient(145deg,#071127 20%,#071127bd 48%,#071127 75%), url('./guide-wafer.svg'), linear-gradient(#152948,#071127); }
  .overview p { max-width: none; }
}
.screens { display: grid; grid-template-columns: repeat(auto-fit,minmax(min(100%,15rem),1fr)); gap: 1rem; }
.screens a { padding: 1.25rem; border-radius: .75rem; border: 1px solid var(--line); background: var(--surface); font-weight: 400; }
.screens a:hover { border-color: var(--accent); }
strong { display: flex; justify-content: space-between; color: var(--text); margin-bottom: .6rem; font-size: 1.1rem; }
input { width: 100%; padding: .9rem; background: var(--field); color: var(--text); border: 1px solid var(--field-line); border-radius: .5rem; font: inherit; }
.filters { display: flex; flex-wrap: wrap; gap: .5rem; margin-top: 1rem; }
button { border-radius: 2rem; padding: .5rem 1rem; color: var(--text); border: 1px solid var(--line); background: var(--surface); font: inherit; cursor: pointer; }
button[aria-pressed=true] { background: var(--accent); color: var(--on-accent); font-weight: 700; }
dl > div { display: grid; grid-template-columns: 28% 1fr; gap: 1rem; padding: 1.15rem 0; border-top: 1px solid var(--line); }
dt { font-weight: 700; }
dd { margin: 0; }
@media (max-width: 640px) {
  dl > div { grid-template-columns: 1fr; gap: .3rem; }
}
</style>
