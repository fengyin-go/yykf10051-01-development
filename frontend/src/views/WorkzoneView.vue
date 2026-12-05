<template>
  <section class="page" data-module="workzone">
    <header class="page-head">
      <div>
        <h2>施工区交接看板</h2>
        <p class="page-desc">
          分段放行只改本施工区本方向，同桩号反向车道保持封闭；领办只发给尚待处置桩号，
          有效领办同步养护方案待派工清单，已放行范围不进入派工。
        </p>
      </div>
      <div class="page-actions">
        <button class="btn primary" data-testid="open-create-workzone" type="button" @click="showCreate = true">
          新建施工区
        </button>
        <button class="btn" type="button" @click="reloadAll">刷新看板</button>
      </div>
    </header>

    <p v-if="errorMessage" class="error-text" role="alert">{{ errorMessage }}</p>
    <p v-if="noticeMessage" class="notice-text" role="status">{{ noticeMessage }}</p>

    <nav class="wz-tabs">
      <button
        v-for="tab in tabs"
        :key="tab.key"
        class="wz-tab"
        :class="{ active: activeTab === tab.key }"
        type="button"
        :data-testid="`tab-${tab.key}`"
        @click="activeTab = tab.key"
      >
        {{ tab.label }}
      </button>
    </nav>

    <!-- 交接看板 -->
    <div v-show="activeTab === 'board'">
      <div v-if="!boards.length" class="table-scroll">
        <table class="data-table"><tbody><tr><td class="empty-state">暂无施工区，先新建封闭施工区</td></tr></tbody></table>
      </div>
      <article v-for="board in boards" :key="board.施工区.id" class="wz-card" :data-testid="`board-${board.施工区.id}`">
        <header class="wz-card-head">
          <div>
            <strong>{{ board.施工区.施工区编号 }} · {{ board.施工区.施工区名称 }}</strong>
            <span class="wz-badge">{{ board.施工区.方向 }}</span>
            <span class="wz-badge">{{ board.施工区.看板状态 }}</span>
          </div>
          <span class="wz-range">{{ board.施工区.起点桩号 }} ～ {{ board.施工区.终点桩号 }}</span>
        </header>
        <div class="stat-row">
          <article class="stat-card">
            <span class="stat-label">封闭总长（米）</span>
            <strong class="stat-value">{{ board.封闭总长 }}</strong>
          </article>
          <article class="stat-card">
            <span class="stat-label">已放行长度（米）</span>
            <strong class="stat-value stat-released">{{ board.已放行长度 }}</strong>
          </article>
          <article class="stat-card">
            <span class="stat-label">已领办长度（米）</span>
            <strong class="stat-value stat-claimed">{{ board.已领办长度 }}</strong>
          </article>
          <article class="stat-card">
            <span class="stat-label">待领长度（米）</span>
            <strong class="stat-value stat-pending">{{ board.待领长度 }}</strong>
          </article>
          <article class="stat-card">
            <span class="stat-label">长度守恒</span>
            <strong class="stat-value">{{ board.长度守恒 ? '是' : '否' }}</strong>
          </article>
        </div>
        <div class="wz-segments">
          <div class="wz-seg-col">
            <h4>放行段</h4>
            <p v-for="seg in board.放行段" :key="seg.区间" class="seg-tag released" :data-testid="`released-${board.施工区.id}`">
              {{ seg.区间 }}（{{ seg.长度 }}米）
            </p>
            <p v-if="!board.放行段.length" class="muted">暂无</p>
          </div>
          <div class="wz-seg-col">
            <h4>已领线段</h4>
            <p v-for="seg in board.已领线段" :key="seg.区间" class="seg-tag claimed">
              {{ seg.区间 }}（{{ seg.长度 }}米）
            </p>
            <p v-if="!board.已领线段.length" class="muted">暂无</p>
          </div>
          <div class="wz-seg-col">
            <h4>尚待处置段（下一班可领办）</h4>
            <p v-for="seg in board.尚待处置段" :key="seg.区间" class="seg-tag pending" :data-testid="`pending-${board.施工区.id}`">
              {{ seg.区间 }}（{{ seg.长度 }}米）
            </p>
            <p v-if="!board.尚待处置段.length" class="muted">已全部处置/放行</p>
          </div>
        </div>
        <p v-if="board.待更正领办.length" class="warn-text">
          有 {{ board.待更正领办.length }} 条领办因放行边界更正而待复核，需重新领取。
        </p>
      </article>
    </div>

    <!-- 分段放行 -->
    <div v-show="activeTab === 'release'">
      <form class="analysis-form" @submit.prevent="submitRelease">
        <label>施工区
          <select v-model="releaseForm.workzoneId" data-testid="release-workzone" required>
            <option value="" disabled>选择施工区</option>
            <option v-for="board in boards" :key="board.施工区.id" :value="String(board.施工区.id)">
              {{ board.施工区.施工区编号 }}（{{ board.施工区.方向 }}）
            </option>
          </select>
        </label>
        <label>放行起点<input v-model="releaseForm.start" data-testid="release-start" placeholder="K12+000" required /></label>
        <label>放行终点<input v-model="releaseForm.end" data-testid="release-end" placeholder="K12+100" required /></label>
        <label>复查员<input v-model="releaseForm.operator" data-testid="release-operator" placeholder="复查员姓名" required /></label>
        <button class="btn primary" data-testid="submit-release" type="submit">登记分段放行</button>
      </form>
      <div class="table-scroll"><table class="data-table">
        <thead><tr><th>施工区</th><th>方向</th><th>放行区间</th><th>长度（米）</th><th>复查员</th></tr></thead>
        <tbody>
          <tr v-for="row in releaseRows" :key="String(row.id)">
            <td>{{ row['施工区编号'] }}</td>
            <td>{{ row['方向'] }}</td>
            <td>{{ row['放行起点'] }}～{{ row['放行终点'] }}</td>
            <td>{{ row['放行长度'] }}</td>
            <td>{{ row['复查员'] || '—' }}</td>
          </tr>
          <tr v-if="!releaseRows.length"><td colspan="5" class="empty-state">暂无放行记录</td></tr>
        </tbody>
      </table></div>
    </div>

    <!-- 领办 -->
    <div v-show="activeTab === 'claim'">
      <form class="analysis-form" @submit.prevent="submitClaim">
        <label>施工区
          <select v-model="claimForm.workzoneId" data-testid="claim-workzone" required>
            <option value="" disabled>选择施工区</option>
            <option v-for="board in boards" :key="board.施工区.id" :value="String(board.施工区.id)">
              {{ board.施工区.施工区编号 }}（{{ board.施工区.方向 }}）
            </option>
          </select>
        </label>
        <label>领办起点<input v-model="claimForm.start" data-testid="claim-start" placeholder="K12+100" required /></label>
        <label>领办终点<input v-model="claimForm.end" data-testid="claim-end" placeholder="K12+300" required /></label>
        <label>工长<input v-model="claimForm.foreman" data-testid="claim-foreman" placeholder="工长姓名" required /></label>
        <label class="check-line">
          <input v-model="claimForm.autoTrim" data-testid="claim-auto-trim" type="checkbox" />
          自动裁剪：只对实际仍待处置段发领办
        </label>
        <button class="btn primary" data-testid="submit-claim" type="submit">提交领办</button>
      </form>
      <p class="page-desc">
        不勾选自动裁剪时为严格模式：申请范围一旦含已放行/已领办桩号，整单退回并回执可领范围供重新领取。
      </p>
      <div class="table-scroll"><table class="data-table">
        <thead><tr><th>领办编号</th><th>施工区</th><th>方向</th><th>实领桩号</th><th>长度（米）</th><th>工长</th><th>状态</th></tr></thead>
        <tbody>
          <tr v-for="row in claimRows" :key="String(row.id)" :data-testid="`claim-row-${row.id}`">
            <td>{{ row['领办编号'] }}</td>
            <td>{{ row['施工区编号'] }}</td>
            <td>{{ row['方向'] }}</td>
            <td>{{ row['实领桩号'] }}</td>
            <td>{{ row['实领长度'] }}</td>
            <td>{{ row['工长'] }}</td>
            <td :class="row['领办状态'] === '待更正' ? 'warn-text' : ''">{{ row['领办状态'] }}</td>
          </tr>
          <tr v-if="!claimRows.length"><td colspan="7" class="empty-state">暂无领办记录</td></tr>
        </tbody>
      </table></div>
    </div>

    <!-- 待派工与方案登记 -->
    <div v-show="activeTab === 'dispatch'">
      <form class="analysis-form" @submit.prevent="submitRepair">
        <label>领办编号
          <select v-model="repairForm.claimCode" data-testid="repair-claim" required>
            <option value="" disabled>选择有效领办</option>
            <option v-for="row in activeClaimRows" :key="String(row.id)" :value="String(row['领办编号'])">
              {{ row['领办编号'] }}｜{{ row['实领桩号'] }}
            </option>
          </select>
        </label>
        <label>病害类型<input v-model="repairForm.disease" data-testid="repair-disease" required /></label>
        <label>处置措施<input v-model="repairForm.measure" data-testid="repair-measure" required /></label>
        <button class="btn primary" data-testid="submit-repair" type="submit">按实领桩号登记养护方案</button>
      </form>
      <div class="table-scroll"><table class="data-table">
        <thead><tr><th>派工编号</th><th>领办</th><th>施工区</th><th>方向</th><th>实领桩号（来自领办清单）</th><th>长度（米）</th><th>工长</th><th>派工状态</th><th>关联方案</th></tr></thead>
        <tbody>
          <tr v-for="row in dispatchItems" :key="String(row.id)" :data-testid="`dispatch-row-${row.id}`">
            <td>{{ row['派工编号'] }}</td>
            <td>{{ row['领办编号'] }}</td>
            <td>{{ row['施工区编号'] }}</td>
            <td>{{ row['方向'] }}</td>
            <td>{{ row['实领桩号'] }}</td>
            <td>{{ row['待派长度'] }}</td>
            <td>{{ row['工长'] }}</td>
            <td :class="row['派工状态'] === '待更正' ? 'warn-text' : ''">{{ row['派工状态'] }}</td>
            <td>{{ row['关联方案编号'] || '—' }}</td>
          </tr>
          <tr v-if="!dispatchItems.length"><td colspan="9" class="empty-state">暂无派工项，先在领办页领取尚待处置桩号</td></tr>
        </tbody>
      </table></div>
    </div>

    <!-- 新建施工区 -->
    <div v-if="showCreate" class="modal-backdrop" data-testid="create-workzone-modal">
      <form class="modal" @submit.prevent="submitCreateWorkzone">
        <h3>新建封闭施工区</h3>
        <label class="create-field"><span>施工区编号</span>
          <input v-model="createForm.code" data-testid="wz-code" required />
        </label>
        <label class="create-field"><span>施工区名称</span>
          <input v-model="createForm.name" data-testid="wz-name" />
        </label>
        <label class="create-field"><span>方向</span>
          <select v-model="createForm.direction" data-testid="wz-direction">
            <option v-for="direction in directions" :key="direction" :value="direction">{{ direction }}</option>
          </select>
        </label>
        <label class="create-field"><span>起点桩号</span>
          <input v-model="createForm.start" data-testid="wz-start" placeholder="K12+000" required />
        </label>
        <label class="create-field"><span>终点桩号</span>
          <input v-model="createForm.end" data-testid="wz-end" placeholder="K12+300" required />
        </label>
        <label class="create-field"><span>负责人</span>
          <input v-model="createForm.owner" data-testid="wz-owner" />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="showCreate = false">取消</button>
          <button class="btn primary" data-testid="submit-wz" type="submit">创建</button>
        </div>
      </form>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import {
  createWorkzone,
  fetchBoards,
  fetchClaims,
  fetchDispatch,
  recordRelease,
  registerClaim,
  registerRepair,
  type ClaimResult,
  type DispatchList,
  type ReleaseResult,
  type WorkzoneBoard,
} from '@/api/workzone'

const tabs = [
  { key: 'board', label: '交接看板' },
  { key: 'release', label: '分段放行' },
  { key: 'claim', label: '路段领办' },
  { key: 'dispatch', label: '待派工与养护方案' },
] as const
const directions = ['东行', '西行', '南行', '北行']

const activeTab = ref<(typeof tabs)[number]['key']>('board')
const boards = ref<WorkzoneBoard[]>([])
const claimRows = ref<Record<string, unknown>[]>([])
const dispatch = ref<DispatchList>({ 待派工: [], 已派工: [], 待更正: [], items: [] })
const errorMessage = ref('')
const noticeMessage = ref('')
const showCreate = ref(false)

const createForm = ref({ code: '', name: '', direction: '东行', start: '', end: '', owner: '' })
const releaseForm = ref({ workzoneId: '', start: '', end: '', operator: '' })
const claimForm = ref({ workzoneId: '', start: '', end: '', foreman: '', autoTrim: false })
const repairForm = ref({ claimCode: '', disease: '', measure: '' })

const releaseRows = computed(() => boards.value.flatMap((board) => board.放行记录))
const activeClaimRows = computed(() => claimRows.value.filter((row) => row['领办状态'] === '有效'))
const dispatchItems = computed(() => dispatch.value.items)

function notify(message: string) {
  noticeMessage.value = message
  window.setTimeout(() => {
    if (noticeMessage.value === message) noticeMessage.value = ''
  }, 6000)
}

async function reloadAll() {
  errorMessage.value = ''
  try {
    const [boardList, claims, dispatchList] = await Promise.all([
      fetchBoards(),
      fetchClaims(),
      fetchDispatch(),
    ])
    boards.value = boardList
    claimRows.value = claims
    dispatch.value = dispatchList
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '看板数据读取失败'
  }
}

async function submitCreateWorkzone() {
  errorMessage.value = ''
  const result = await createWorkzone({
    施工区编号: createForm.value.code,
    施工区名称: createForm.value.name,
    方向: createForm.value.direction,
    起点桩号: createForm.value.start,
    终点桩号: createForm.value.end,
    负责人: createForm.value.owner,
  })
  if (!result.ok) {
    errorMessage.value = result.message
    return
  }
  showCreate.value = false
  createForm.value = { code: '', name: '', direction: '东行', start: '', end: '', owner: '' }
  notify('施工区已创建并进入交接看板')
  await reloadAll()
}

async function submitRelease() {
  errorMessage.value = ''
  const result = await recordRelease(Number(releaseForm.value.workzoneId), {
    放行起点: releaseForm.value.start,
    放行终点: releaseForm.value.end,
    复查员: releaseForm.value.operator,
  })
  if (!result.ok) {
    errorMessage.value = result.message
    return
  }
  const data = result.data as ReleaseResult
  notify(
    `放行已登记，当前待领长度 ${data.待领长度} 米` +
      (data.更正领办编号.length ? `；${data.更正领办编号.length} 条领办被标记待更正` : ''),
  )
  releaseForm.value.start = ''
  releaseForm.value.end = ''
  await reloadAll()
}

async function submitClaim() {
  errorMessage.value = ''
  const result = await registerClaim(
    Number(claimForm.value.workzoneId),
    {
      领办起点: claimForm.value.start,
      领办终点: claimForm.value.end,
      工长: claimForm.value.foreman,
    },
    claimForm.value.autoTrim,
  )
  if (!result.ok) {
    errorMessage.value = result.message
    return
  }
  const data = result.data as ClaimResult
  notify(
    `领办 ${data.领办.领办编号} 已发放：${data.领办.实领桩号}（${data.领办.实领长度}米）` +
      (data.裁退范围 !== '无' ? `；裁退范围：${data.裁退范围}` : ''),
  )
  claimForm.value.start = ''
  claimForm.value.end = ''
  await reloadAll()
}

async function submitRepair() {
  errorMessage.value = ''
  const result = await registerRepair({
    领办编号: repairForm.value.claimCode,
    病害类型: repairForm.value.disease,
    处置措施: repairForm.value.measure,
  })
  if (!result.ok) {
    errorMessage.value = result.message
    return
  }
  notify('养护方案已按领办清单的实领桩号登记，可到养护方案模块执行方案确认')
  repairForm.value = { claimCode: '', disease: '', measure: '' }
  await reloadAll()
}

onMounted(reloadAll)
</script>

<style scoped>
.wz-tabs { display: flex; gap: 8px; margin: 8px 0 16px; flex-wrap: wrap; }
.wz-tab { border: 1px solid var(--border); background: #fff; border-radius: 8px; padding: 8px 16px; cursor: pointer; }
.wz-tab.active { background: var(--brand); border-color: var(--brand); color: #fff; font-weight: 600; }
.wz-card { background: #fff; border: 1px solid var(--border); border-radius: 12px; padding: 16px; margin-bottom: 16px; }
.wz-card-head { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }
.wz-badge { display: inline-block; margin-left: 8px; padding: 2px 10px; border-radius: 999px; background: #e6ede7; font-size: 12px; }
.wz-range { color: var(--muted); font-size: 13px; }
.wz-segments { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-top: 12px; }
.wz-seg-col h4 { margin: 0 0 8px; font-size: 13px; color: var(--muted); }
.seg-tag { margin: 4px 0; padding: 6px 10px; border-radius: 6px; font-size: 13px; }
.seg-tag.released { background: #e7f2ec; color: #1f6f43; }
.seg-tag.claimed { background: #e8effc; color: #1f4fb1; }
.seg-tag.pending { background: #fdf1e3; color: #ab6e29; }
.stat-released { color: #1f6f43; }
.stat-claimed { color: #1f4fb1; }
.stat-pending { color: #ab6e29; }
.muted { color: var(--muted); font-size: 13px; }
.warn-text { color: #b42318; font-weight: 600; }
.notice-text { background: #e7f2ec; color: #1f6f43; padding: 8px 12px; border-radius: 8px; font-size: 13px; }
.check-line { flex-direction: row !important; align-items: center; gap: 6px; }
.check-line input { width: auto; }
@media (max-width: 900px) {
  .wz-segments { grid-template-columns: 1fr; }
}
</style>
