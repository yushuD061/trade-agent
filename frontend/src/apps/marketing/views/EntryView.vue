<script setup lang="ts">
import { computed, ref } from 'vue'
import { useUiStore } from '@/shared/stores'

type Locale = 'zh' | 'en' | 'de'
const store = useUiStore()
const locale = computed(() => (['zh', 'en', 'de'].includes(store.locale) ? store.locale as Locale : 'zh'))
const messages = {
  zh: {
    nav: ['产品', '行业方案', '安全能力', '资源', '公司'],
    procurement: '采购咨询', login: '客户门户', eyebrow: '外贸数据服务 · 可核验工作流',
    title: '让采购、行业方案和安全能力，落到一条可核验的业务链上',
    lede: 'NanoClaw 将询盘、产品资料、审批和跟进串成一条可追踪的工作流，帮助外贸团队从邮件和文件中找到下一步，并把需要人工确认的地方明确标出来。',
    primary: '预约采购沟通', secondary: '查看工作场景',
    visualTitle: '询盘处理工作台', visualMeta: '已授权演示数据',
    steps: ['读取询盘和附件', '核对产品与交付条件', '人工确认报价边界', '留下可追溯的交接记录'],
    done: '已完成', review: '待人工确认', pending: '待补充',
    proofKicker: '先看证据，再看主张', proofTitle: '把能核验的内容写清楚，不能核验的内容标为待补充。',
    proof: [
      ['服务范围', '询盘整理、知识资料、审批节点、客户跟进', '当前代码与演示工作流可核验'],
      ['客户案例', '待补充', '需要获得授权的客户名称、行业和结果'],
      ['认证与数字', '待补充', '需要提供证书、审计范围或可公开统计口径'],
    ],
    productsKicker: '产品', productsTitle: '采购团队每天要找的，不只是一个工具。',
    products: [
      ['采购情报工作台', '把询盘、附件、产品资料和下一步动作放在同一条工作流中。', 'workspace'],
      ['行业方案', '按真实交付场景组织规格、报价和审核边界；具体行业案例待补充。', 'industry'],
      ['客户协作门户', '客户可以恢复会话、提交问题、查看公开查询和任务进度。', 'portal'],
    ],
    industryKicker: '行业方案', industryTitle: '从真实业务动作开始，而不是从口号开始。',
    industries: [
      ['大宗原料采购', '铜、铝、纸浆等演示商品目录', '规格、包装、来源和报价字段需在采购沟通中确认'],
      ['询盘到报价', '读取邮件和文件，整理成可复核的草稿', '审批与收件人白名单保留人工边界'],
      ['客户交付跟进', '会话、任务和文件上下文持续关联', '交付时效与客户案例数据待补充'],
    ],
    securityKicker: '安全能力', securityTitle: '安全边界写在流程里，不藏在宣传语里。',
    security: [
      ['认证与会话', '客户认证使用 HttpOnly 会话 Cookie，并配合 CSRF 校验。'],
      ['来源限制', '同源请求、Origin 白名单和带凭据的 CORS 约束访问来源。'],
      ['并发与幂等', 'ETag / If-Match 和 Idempotency-Key 用于需要确认的写操作。'],
      ['人工确认', '报价、投递和高影响动作不会被自动化流程静默跳过。'],
    ],
    resourcesKicker: '资源', resourcesTitle: '先从可打开、可复核的资源开始。',
    resources: [['演示商品目录', '查看规格、配送说明和明确的“非报价”边界', '/product'], ['工作台预览', '查看询盘、文件和工作流快照如何连接', '/workspace-vue'], ['采购资料包', '认证、SLA、数据范围和案例材料待补充', '#procurement']],
    casesKicker: '客户案例', casesTitle: '授权案例待补充', casesText: '目前没有可公开展示的客户名称、Logo 或业务结果。获得书面授权后，这里将按行业、问题、部署范围和可核验结果呈现。',
    companyKicker: '公司信息', companyTitle: '把服务边界和责任人说清楚。', companyText: '公司注册信息、办公地点、服务区域、数据处理主体和支持时段待补充。请在上线前提供可公开核验的公司资料。',
    procurementKicker: '采购沟通', procurementTitle: '带着你的真实流程来，我们先确认边界。', procurementText: '填写工作邮箱后，我们会引导你进入客户门户。不要在此提交生产密码、客户隐私或未脱敏附件。', email: '工作邮箱', password: '设置门户密码', submit: '创建客户账号', success: '注册成功，正在打开客户门户。',
  },
  en: {
    nav: ['Products', 'Industry solutions', 'Security', 'Resources', 'Company'], procurement: 'Talk to procurement', login: 'Customer portal', eyebrow: 'Trade data services · Verifiable workflows', title: 'Put procurement, industry solutions and security on one verifiable operating chain.', lede: 'NanoClaw connects inquiries, product material, approvals and follow-up into a traceable workflow. Teams can see the next action and the points that still require a person.', primary: 'Start a procurement conversation', secondary: 'See the work in context', visualTitle: 'Inquiry operations workspace', visualMeta: 'Authorized demo data', steps: ['Read inquiry and attachments', 'Check product and delivery terms', 'Confirm quote boundaries', 'Leave a traceable handoff'], done: 'Complete', review: 'Human review', pending: 'To be supplied', proofKicker: 'Evidence before claims', proofTitle: 'We show what can be checked and label the rest as pending.', proof: [['Service scope', 'Inquiry intake, knowledge, approvals and follow-up', 'Verifiable in the current demo workflow'], ['Customer stories', 'To be supplied', 'Requires authorized customer name, industry and result'], ['Certifications and metrics', 'To be supplied', 'Requires certificates, audit scope or public metric definition']], productsKicker: 'Products', productsTitle: 'Procurement teams need a working chain, not another disconnected tool.', products: [['Procurement operations', 'Connect inquiries, attachments, product material and next actions in one workflow.', 'workspace'], ['Industry solutions', 'Organize specifications, quotes and approval boundaries around delivery work. Case evidence pending.', 'industry'], ['Customer collaboration', 'Customers can restore sessions, submit questions and follow public tasks.', 'portal']], industryKicker: 'Industry solutions', industryTitle: 'Start with the work people actually do.', industries: [['Bulk material procurement', 'Copper, aluminium and pulp demo catalog', 'Specifications, packing, origin and quote fields require confirmation'], ['Inquiry to quote', 'Read email and files into a reviewable draft', 'Approval and recipient allowlists keep a human boundary'], ['Delivery follow-up', 'Keep conversations, tasks and file context together', 'Lead-time evidence and customer results pending']], securityKicker: 'Security', securityTitle: 'Security boundaries live in the workflow, not in a slogan.', security: [['Identity and sessions', 'Customer auth uses HttpOnly session cookies with CSRF validation.'], ['Origin controls', 'Same-origin requests, Origin allowlists and credentialed CORS constrain access.'], ['Concurrency and idempotency', 'ETag / If-Match and Idempotency-Key protect confirmed writes.'], ['Human confirmation', 'Quotes, delivery and high-impact actions are not silently automated.']], resourcesKicker: 'Resources', resourcesTitle: 'Open the resources that can be reviewed today.', resources: [['Demo catalog', 'See specifications, delivery notes and the explicit non-quote boundary', '/product'], ['Workspace preview', 'See how inquiries, files and workflow snapshots connect', '/workspace-vue'], ['Procurement pack', 'Certifications, SLA, data scope and cases to be supplied', '#procurement']], casesKicker: 'Customer stories', casesTitle: 'Authorized customer stories: to be supplied', casesText: 'No customer name, logo or outcome is publicly available yet. With written authorization, this section will show industry, problem, deployment scope and verifiable result.', companyKicker: 'Company', companyTitle: 'Make the service boundary and accountable team clear.', companyText: 'Company registration, office, service region, data controller and support hours are to be supplied before launch.', procurementKicker: 'Procurement', procurementTitle: 'Bring the real workflow. We will confirm the boundary first.', procurementText: 'Use a work email and we will guide you to the customer portal. Do not submit production passwords, personal data or unredacted files.', email: 'Work email', password: 'Set a portal password', submit: 'Create customer account', success: 'Registration complete. Opening the customer portal.',
  },
  de: {
    nav: ['Produkte', 'Branchenlösungen', 'Sicherheit', 'Ressourcen', 'Unternehmen'], procurement: 'Einkaufsgespräch', login: 'Kundenportal', eyebrow: 'Außenhandelsdaten · Nachvollziehbare Abläufe', title: 'Beschaffung, Branchenlösung und Sicherheit in einer prüfbaren Prozesskette.', lede: 'NanoClaw verbindet Anfragen, Produktdaten, Freigaben und Nachverfolgung. Teams sehen den nächsten Schritt und die Stellen, die menschliche Prüfung benötigen.', primary: 'Einkaufsgespräch starten', secondary: 'Arbeitsablauf ansehen', visualTitle: 'Arbeitsplatz für Anfragen', visualMeta: 'Freigegebene Demodaten', steps: ['Anfrage und Anhänge lesen', 'Produkt und Lieferung prüfen', 'Angebotsgrenzen bestätigen', 'Nachvollziehbare Übergabe'], done: 'Erledigt', review: 'Prüfung nötig', pending: 'Nachzureichen', proofKicker: 'Nachweis vor Aussage', proofTitle: 'Prüfbare Inhalte werden gezeigt, fehlende Inhalte bleiben gekennzeichnet.', proof: [['Leistungsumfang', 'Anfragen, Wissen, Freigaben und Nachverfolgung', 'Im aktuellen Demo-Ablauf prüfbar'], ['Kundenfälle', 'Nachzureichen', 'Freigegebener Kunde, Branche und Ergebnis erforderlich'], ['Zertifikate und Kennzahlen', 'Nachzureichen', 'Zertifikate, Auditumfang oder öffentliche Definition erforderlich']], productsKicker: 'Produkte', productsTitle: 'Einkaufsteams brauchen eine belastbare Kette.', products: [['Beschaffungsarbeitsplatz', 'Anfragen, Anhänge, Produktdaten und nächste Schritte verbinden.', 'workspace'], ['Branchenlösungen', 'Spezifikationen, Angebote und Freigabegrenzen an der Lieferung ausrichten.', 'industry'], ['Kundenportal', 'Kunden können Sitzungen wieder aufnehmen, Fragen stellen und Aufgaben verfolgen.', 'portal']], industryKicker: 'Branchenlösungen', industryTitle: 'Mit echten Arbeitsschritten beginnen.', industries: [['Rohstoffbeschaffung', 'Demo-Katalog für Kupfer, Aluminium und Zellstoff', 'Spezifikationen und Lieferdaten müssen bestätigt werden'], ['Anfrage bis Angebot', 'E-Mail und Dateien in einen prüfbaren Entwurf überführen', 'Freigaben und Empfängerlisten sichern die menschliche Grenze'], ['Liefernachverfolgung', 'Gespräche, Aufgaben und Dateikontext verbinden', 'Lieferzeit und Kundenergebnisse nachzureichen']], securityKicker: 'Sicherheit', securityTitle: 'Sicherheitsgrenzen sind Teil des Ablaufs.', security: [['Identität und Sitzungen', 'HttpOnly-Sitzungscookies und CSRF-Prüfung für Kunden.'], ['Herkunftskontrollen', 'Same-Origin, Origin-Allowlist und CORS mit Credentials begrenzen den Zugriff.'], ['Nebenläufigkeit', 'ETag / If-Match und Idempotency-Key schützen bestätigte Änderungen.'], ['Menschliche Bestätigung', 'Angebote und wirkungsvolle Aktionen werden nicht still automatisiert.']], resourcesKicker: 'Ressourcen', resourcesTitle: 'Heute prüfbare Ressourcen öffnen.', resources: [['Demo-Katalog', 'Spezifikationen und klare Nicht-Angebotsgrenze ansehen', '/product'], ['Arbeitsplatz-Vorschau', 'Anfragen, Dateien und Workflow-Snapshots ansehen', '/workspace-vue'], ['Einkaufsunterlagen', 'Zertifikate, SLA, Datenumfang und Fälle nachzureichen', '#procurement']], casesKicker: 'Kundenfälle', casesTitle: 'Freigegebene Kundenfälle: nachzureichen', casesText: 'Noch keine öffentlich freigegebenen Namen, Logos oder Ergebnisse. Nach schriftlicher Freigabe zeigen wir Branche, Problem, Umfang und Ergebnis.', companyKicker: 'Unternehmen', companyTitle: 'Leistungsgrenzen und Verantwortung sichtbar machen.', companyText: 'Register, Büro, Servicegebiet, Datenverantwortlicher und Supportzeiten sind vor dem Start nachzureichen.', procurementKicker: 'Einkauf', procurementTitle: 'Bringen Sie den echten Ablauf mit.', procurementText: 'Mit einer Arbeits-E-Mail führen wir Sie zum Kundenportal. Keine Produktionspasswörter oder unredigierte Dateien senden.', email: 'Arbeits-E-Mail', password: 'Portalpasswort festlegen', submit: 'Kundenkonto erstellen', success: 'Registrierung abgeschlossen. Kundenportal wird geöffnet.',
  },
} as const
const t = computed(() => messages[locale.value])
const email = ref(''), password = ref(''), status = ref(''), busy = ref(false)
async function register() {
  busy.value = true; status.value = ''
  try {
    const config = await fetch('/api/ui/config').then(r => r.json())
    const origin = config.customer_portal_url || ''
    const csrf = decodeURIComponent(document.cookie.split('; ').find(item => item.startsWith('nanoclaw_customer_csrf='))?.split('=')[1] ?? '')
    const headers = { 'Content-Type': 'application/json', ...(csrf ? { 'X-CSRF-Token': csrf } : {}) }
    const payload = { email: email.value, password: password.value, locale: locale.value }
    const registered = await fetch(`${origin}/api/customer/auth/register`, { method: 'POST', headers, credentials: 'include', body: JSON.stringify(payload) })
    if (!registered.ok) throw new Error((await registered.json()).detail || 'registration_failed')
    const loggedIn = await fetch(`${origin}/api/customer/auth/login`, { method: 'POST', headers, credentials: 'include', body: JSON.stringify(payload) })
    if (!loggedIn.ok) throw new Error((await loggedIn.json()).detail || 'login_failed')
    status.value = t.value.success
    window.setTimeout(() => { window.location.href = `${origin}/` }, 250)
  } catch (error) { status.value = error instanceof Error ? error.message : 'registration_failed' }
  finally { busy.value = false }
}
</script>

<template>
  <main class="marketing-page" data-entry="marketing">
    <header class="marketing-nav"><a class="marketing-brand" href="/official"><span>NC</span><b>NanoClaw</b></a><nav><a href="#products">{{ t.nav[0] }}</a><a href="#industry">{{ t.nav[1] }}</a><a href="#security">{{ t.nav[2] }}</a><a href="#resources">{{ t.nav[3] }}</a><a href="#company">{{ t.nav[4] }}</a></nav><div class="marketing-actions"><button v-for="item in ['zh','en','de']" :key="item" type="button" :class="{active:locale===item}" @click="store.setLocale(item as Locale)">{{ item.toUpperCase() }}</button><a class="outline-link" href="/customer">{{ t.login }}</a></div></header>
    <section class="marketing-hero"><div class="hero-copy"><p class="marketing-kicker">{{ t.eyebrow }}</p><h1>{{ t.title }}</h1><p class="marketing-lede">{{ t.lede }}</p><div class="marketing-hero-actions"><a class="marketing-button" href="#procurement">{{ t.primary }} <span>→</span></a><a class="marketing-text-link" href="#work-scene">{{ t.secondary }} <span>↓</span></a></div></div><div id="work-scene" class="workflow-preview"><div class="workflow-preview-head"><span class="live-dot"/><strong>{{ t.visualTitle }}</strong><small>{{ t.visualMeta }}</small></div><div v-for="(step,index) in t.steps" :key="step" class="workflow-step"><b :class="{done:index<2,active:index===2}">{{ index < 2 ? '✓' : index + 1 }}</b><span>{{ step }}<small>{{ index < 2 ? t.done : index === 2 ? t.review : t.pending }}</small></span></div><footer><span>RFQ-2025-017</span><span>ETag · 人工确认</span></footer></div></section>
    <section class="proof-strip"><p>{{ t.proofKicker }}</p><div v-for="item in t.proof" :key="item[0]"><strong>{{ item[0] }}</strong><span>{{ item[1] }}</span><small>{{ item[2] }}</small></div></section>
    <section id="products" class="marketing-section"><p class="marketing-kicker">{{ t.productsKicker }}</p><h2>{{ t.productsTitle }}</h2><div class="marketing-grid product-grid"><article v-for="(item,index) in t.products" :key="item[0]"><span class="card-index">0{{ index + 1 }}</span><h3>{{ item[0] }}</h3><p>{{ item[1] }}</p><small>{{ item[2] }}</small></article></div></section>
    <section id="industry" class="marketing-section section-band"><p class="marketing-kicker">{{ t.industryKicker }}</p><h2>{{ t.industryTitle }}</h2><div class="industry-grid"><article v-for="item in t.industries" :key="item[0]"><h3>{{ item[0] }}</h3><strong>{{ item[1] }}</strong><p>{{ item[2] }}</p></article></div></section>
    <section id="security" class="marketing-section"><p class="marketing-kicker">{{ t.securityKicker }}</p><h2>{{ t.securityTitle }}</h2><div class="security-grid"><article v-for="(item,index) in t.security" :key="item[0]"><span>0{{ index + 1 }}</span><h3>{{ item[0] }}</h3><p>{{ item[1] }}</p></article></div></section>
    <section id="resources" class="marketing-section section-band"><p class="marketing-kicker">{{ t.resourcesKicker }}</p><h2>{{ t.resourcesTitle }}</h2><div class="resource-list"><a v-for="item in t.resources" :key="item[0]" :href="item[2]"><span><strong>{{ item[0] }}</strong><small>{{ item[1] }}</small></span><b>↗</b></a></div></section>
    <section id="cases" class="marketing-section evidence-section"><p class="marketing-kicker">{{ t.casesKicker }}</p><h2>{{ t.casesTitle }}</h2><p>{{ t.casesText }}</p><span class="pending-tag">{{ t.pending }}</span></section>
    <section id="company" class="marketing-section company-section"><p class="marketing-kicker">{{ t.companyKicker }}</p><h2>{{ t.companyTitle }}</h2><p>{{ t.companyText }}</p><span class="pending-tag">{{ t.pending }}</span></section>
    <section id="procurement" class="marketing-trial"><div><p class="marketing-kicker">{{ t.procurementKicker }}</p><h2>{{ t.procurementTitle }}</h2><p>{{ t.procurementText }}</p></div><form @submit.prevent="register"><label>{{ t.email }}<input v-model="email" type="email" required autocomplete="email"></label><label>{{ t.password }}<input v-model="password" type="password" required minlength="1" autocomplete="new-password"></label><button class="marketing-button" :disabled="busy">{{ t.submit }} <span>→</span></button><p role="status">{{ status }}</p></form></section>
    <footer class="marketing-footer"><span>NanoClaw · {{ t.pending }}</span><a href="/customer">{{ t.login }} →</a></footer>
  </main>
</template>
