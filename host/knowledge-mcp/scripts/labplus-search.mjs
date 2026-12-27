// SPDX-FileCopyrightText: 2026 Labplus
// SPDX-License-Identifier: Apache-2.0
// Board-local lexical retrieval with bilingual concepts. Keep the index in
// memory per snapshot, including for stateless HTTP requests.
const indexes = new WeakMap()
const concepts = [
  ['表格', '电子表', '单元格', '工作表', 'excel', 'csv', 'spreadsheet', 'table', 'sheet'],
  ['音乐', '歌曲', '放歌', '听歌', '播放器', '曲目', 'mp3', 'music', 'playlist', 'song'],
  ['摄像头', '相机', '取景', '摄像', 'camera', 'snapshot', 'viewfinder'],
  ['预览', '实时画面', '实时视频', 'preview', 'live view'],
  ['按键', '按钮', '按下', 'button', 'keys'],
  ['录音', '麦克风', '录制', 'record', 'microphone'],
  ['播放', '播音', 'playback', 'play'],
  ['小游戏', '游戏', '精灵', '碰撞', 'sprite', 'game', 'collision'],
  ['折线图', '趋势图', '曲线图', 'sparkline', 'line chart'],
  ['局部刷新', '局部更新', '脏矩形', '脏区', '部分刷新', 'partial update', 'dirty region'],
  ['屏幕', '显示屏', '液晶屏', 'lcd', 'screen', 'display'],
  ['控件', '组件', '界面', '图形界面', 'widget', 'lpui', 'user interface'],
  ['灯带', '彩灯', '灯珠', '全彩灯', 'neopixel', 'ws2812'],
  ['温度', '气温', '温湿度', 'temperature'],
  ['湿度', '温湿度', 'humidity'],
  ['无线网络', '联网', '无线网', 'wifi', 'wi-fi', 'wlan'],
  ['测距', '距离', '超声波', 'distance', 'ultrasonic'],
  ['引脚', '管脚', '针脚', 'gpio', 'pin'],
  ['舵机', '伺服电机', 'servo'],
  ['加速度', '运动传感器', '六轴', 'imu', 'accelerometer'],
  ['二维码', '扫码', 'qr code', 'qrcode'],
  ['电机', '马达', 'motor'],
  ['刷卡', '读卡', 'rfid'],
]
const normalize = text => text.normalize('NFKC').toLowerCase().trim()
const word = /[a-z0-9]+|[\p{Script=Han}]+/gu
function terms(text) {
  const tokens = new Set()
  for (const [i, names] of concepts.entries()) {
    for (const name of names) {
      if (/^[a-z]/.test(name) ? new RegExp('\\b' + name + 's?\\b').test(text) : text.includes(name)) {
        tokens.add('@' + i)
        break
      }
    }
  }
  for (const [part] of text.matchAll(word)) {
    if (/^[a-z0-9]/.test(part)) {
      if (part.length > 1 && !['how','to','the','and','with','on','can','use','for','an'].includes(part)) tokens.add(part)
    } else {
      for (let i = 1; i < part.length; i++) tokens.add(part.slice(i - 1, i + 1))
    }
  }
  return tokens
}

function index(board) {
  if (indexes.has(board)) return indexes.get(board)
  const docs = [], frequencies = new Map()
  function add(kind, id, title, body, meta = {}) {
    const heading = normalize(id.replace(/[._-]/g, ' ') + ' ' + title)
    const keys = terms(heading)
    const all = terms(heading + ' ' + normalize(body))
    for (const key of all) frequencies.set(key, (frequencies.get(key) || 0) + 1)
    docs.push({kind, id, title, body, keys, all, meta})
  }
  for (const e of board.examples) add('example', e.id, e.title, [e.description, e.observe, e.change].filter(Boolean).join(' '), {external: Boolean(e.requires?.external?.length || e.requires?.accessories?.length)})
  for (const group of Object.values(board.modules)) {
    for (const s of group) add('api', s.id, s.signatures.join(' · '), s.doc || '')
  }
  for (const g of board.guides) add('guide', g.id, g.title, g.body, {lang:g.lang})
  for (const f of board.features || []) {
    if (board.capabilities.includes(f.id)) add('capability', f.id, f.name, f.note || '')
  }
  const result = {docs, frequencies}
  indexes.set(board, result)
  return result
}

export function searchKnowledge(board, query, limit = 8, kind) {
  const {docs, frequencies} = index(board)
  const text = normalize(query)
  if (!text) return []
  const tokens = [...terms(text)]
  const hits = []
  for (const d of docs) {
    if (kind && kind !== d.kind) continue
    const exact = normalize(d.id) === text
    let score = exact ? 10000 : normalize(d.title).includes(text) ? 30 : 0
    const matched = []
    for (const token of tokens) {
      if (!d.all.has(token)) continue
      const concept = token.startsWith('@')
      score += Math.log(1 + docs.length / frequencies.get(token)) * (d.keys.has(token) ? 3 : 1) * (concept ? 2 : 1)
      matched.push(concept ? concepts[Number(token.slice(1))][0] : token)
    }
    if (!score) continue
    if (!exact && d.kind === 'example' && !d.meta.external) score *= 1.4
    if (!exact && d.kind === 'api' && d.id.split('.').length > 2) score *= 0.8
    hits.push({d, score, matched})
  }
  return hits.sort((a,b) => b.score - a.score).slice(0, limit).map(({d, matched}) => {
    const at = Math.max(0, normalize(d.body).indexOf(text) - 70)
    return { kind:d.kind, id:d.id, title:d.title, ...d.meta, matched:[...new Set(matched)].slice(0,8), excerpt:d.body.slice(at, at + 250) }
  })
}
