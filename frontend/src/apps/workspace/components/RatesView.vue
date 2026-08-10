<script setup lang="ts">
import { ArrowRightLeft, ChevronDown, ChevronUp, RefreshCw, TrendingUp } from 'lucide-vue-next'
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ErrorState, LoadingState } from '@/shared/components'

interface CountryCurrency { country: string; flag: string; currency: string }

const countries: CountryCurrency[] = [
  { country: 'china', flag: '🇨🇳', currency: 'CNY' },
  { country: 'usa', flag: '🇺🇸', currency: 'USD' },
  { country: 'germany', flag: '🇩🇪', currency: 'EUR' },
  { country: 'uk', flag: '🇬🇧', currency: 'GBP' },
  { country: 'japan', flag: '🇯🇵', currency: 'JPY' },
  { country: 'switzerland', flag: '🇨🇭', currency: 'CHF' },
  { country: 'canada', flag: '🇨🇦', currency: 'CAD' },
  { country: 'australia', flag: '🇦🇺', currency: 'AUD' },
  { country: 'singapore', flag: '🇸🇬', currency: 'SGD' },
  { country: 'hongkong', flag: '🇭🇰', currency: 'HKD' },
  { country: 'uae', flag: '🇦🇪', currency: 'AED' },
  { country: 'saudi', flag: '🇸🇦', currency: 'SAR' },
]

const { locale, t } = useI18n()
const amount = ref(1000)
const fromCountry = ref('china')
const toCountry = ref('usa')
const rates = ref<Record<string, number>>({})
const loading = ref(false)
const error = ref('')
const updatedAt = ref<Date | null>(null)
const fromExpanded = ref(false)
const toExpanded = ref(false)

const source = computed(() => countries.find((item) => item.country === fromCountry.value) ?? countries[0])
const target = computed(() => countries.find((item) => item.country === toCountry.value) ?? countries[1])
const conversionRate = computed(() => rates.value[target.value.currency] ?? 0)
const converted = computed(() => Math.max(0, Number(amount.value) || 0) * conversionRate.value)
const market = computed(() => countries.filter((item) => item.currency !== source.value.currency).slice(0, 8))
const number = (value: number, digits = 2) => new Intl.NumberFormat(locale.value, { maximumFractionDigits: digits, minimumFractionDigits: digits }).format(value)

async function load() {
  loading.value = true
  error.value = ''
  try {
    const response = await fetch(`https://open.er-api.com/v6/latest/${encodeURIComponent(source.value.currency)}`)
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    const payload = await response.json()
    if (!payload.rates) throw new Error('exchange_rate_failed')
    rates.value = payload.rates
    updatedAt.value = new Date((payload.time_last_update_unix ?? Date.now() / 1000) * 1000)
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : 'exchange_rate_failed'
  } finally {
    loading.value = false
  }
}

function selectFrom(country: string) {
  if (country === toCountry.value) toCountry.value = fromCountry.value
  fromCountry.value = country
  void load()
}
function selectTo(country: string) {
  if (country === fromCountry.value) fromCountry.value = toCountry.value
  toCountry.value = country
}
function swap() {
  const previous = fromCountry.value
  fromCountry.value = toCountry.value
  toCountry.value = previous
  void load()
}

onMounted(() => void load())
</script>

<template>
  <section class="view active rates-view" aria-labelledby="rates-title">
    <header class="stage-header rates-header">
      <div class="title-block">
        <h2 id="rates-title">{{ t('workspace.nav.rates') }}</h2>
        <p>{{ t('workspace.rates.hint') }}</p>
      </div>
      <button class="secondary-button" type="button" :disabled="loading" @click="load">
        <RefreshCw :class="{ spinning: loading }" />{{ t('workspace.rates.refresh') }}
      </button>
    </header>

    <div class="rates-content rates-redesign">
      <div class="rates-intro">
        <span>{{ t('workspace.rates.kicker') }}</span>
        <h3>{{ t('workspace.rates.heading') }}</h3>
        <p>{{ t('workspace.rates.description') }}</p>
      </div>

      <section class="country-converter" aria-label="Currency converter">
        <div class="amount-field">
          <label for="rate-amount">{{ t('workspace.rates.amount') }}</label>
          <div><input id="rate-amount" v-model.number="amount" type="number" min="0" step="any"><b>{{ source.currency }}</b></div>
        </div>

        <div class="country-picker-grid">
          <div class="country-picker" :class="{ expanded: fromExpanded }" @click="toExpanded=false">
            <button class="country-picker-toggle" type="button" :aria-expanded="fromExpanded" @click="fromExpanded=!fromExpanded"><span><small>{{ t('workspace.rates.from') }}</small><strong>{{source.flag}} {{t(`workspace.rates.countries.${source.country}`)}} · {{source.currency}}</strong></span><ChevronUp v-if="fromExpanded"/><ChevronDown v-else/></button>
          </div>
          <button class="country-swap" type="button" :aria-label="t('workspace.rates.swap')" @click="swap"><ArrowRightLeft /></button>
          <div class="country-picker" :class="{ expanded: toExpanded }" @click="fromExpanded=false">
            <button class="country-picker-toggle" type="button" :aria-expanded="toExpanded" @click="toExpanded=!toExpanded"><span><small>{{ t('workspace.rates.to') }}</small><strong>{{target.flag}} {{t(`workspace.rates.countries.${target.country}`)}} · {{target.currency}}</strong></span><ChevronUp v-if="toExpanded"/><ChevronDown v-else/></button>
          </div>
        </div>
        <div v-if="fromExpanded || toExpanded" class="country-option-scroller" :aria-label="fromExpanded ? t('workspace.rates.from') : t('workspace.rates.to')">
          <button v-for="item in countries" :key="`${fromExpanded ? 'from' : 'to'}-${item.country}`" type="button" :class="{ active: item.country === (fromExpanded ? fromCountry : toCountry) }" :aria-pressed="item.country === (fromExpanded ? fromCountry : toCountry)" @click="fromExpanded ? (selectFrom(item.country), fromExpanded=false) : (selectTo(item.country), toExpanded=false)">
            <i>{{ item.flag }}</i><span><strong>{{ t(`workspace.rates.countries.${item.country}`) }}</strong><small>{{ item.currency }}</small></span>
          </button>
        </div>

        <LoadingState v-if="loading && !Object.keys(rates).length" />
        <ErrorState v-else-if="error && !Object.keys(rates).length" :message="error" @retry="load" />
        <div v-else class="conversion-result">
          <div><span>{{ source.flag }} {{ number(Number(amount) || 0) }} {{ source.currency }}</span><ArrowRightLeft /><span>{{ target.flag }} {{ target.currency }}</span></div>
          <strong>{{ number(converted) }} <small>{{ target.currency }}</small></strong>
          <p>1 {{ source.currency }} = {{ number(conversionRate, 4) }} {{ target.currency }}</p>
        </div>
        <footer class="rate-meta">
          <span><i class="status-dot" :class="{ connecting: loading, offline: !!error }" />{{ updatedAt ? t('workspace.rates.updated', { time: updatedAt.toLocaleString(locale) }) : t('workspace.rates.waiting') }}</span>
          <span>{{ t('workspace.rates.source') }}</span>
        </footer>
      </section>

      <section v-if="Object.keys(rates).length" class="market-section">
        <header><div><span>{{ t('workspace.rates.market') }}</span><h4>{{ t('workspace.rates.popular', { currency: source.currency }) }}</h4></div><TrendingUp /></header>
        <div class="rates-grid">
          <article v-for="item in market" :key="item.currency"><span><i>{{ item.flag }}</i>{{ t(`workspace.rates.countries.${item.country}`) }}</span><strong>{{ number(rates[item.currency] ?? 0, 4) }}</strong><small>{{ item.currency }}</small></article>
        </div>
      </section>
    </div>
  </section>
</template>
