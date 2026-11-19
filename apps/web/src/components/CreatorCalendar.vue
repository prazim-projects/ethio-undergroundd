<template>
  <section class="streak-card" aria-labelledby="streak-heading">
    <div class="streak-card-heading"><h2 id="streak-heading">Your creative rhythm</h2><RouterLink to="/rewards-rules" class="streak-rules-link">Rules</RouterLink></div>
    <div class="streak-kind-tabs" aria-label="Streak type"><button type="button" :aria-pressed="kind === 'login'" @click="kind = 'login'">Login fire</button><button type="button" :aria-pressed="kind === 'upload'" @click="kind = 'upload'">Upload fire</button></div>
    <p v-if="loading && !result" class="muted" role="status">Loading your streak...</p>
    <p v-if="error" role="alert" class="form-error">{{ error }} <button type="button" class="text-button" @click="load(false)">Try again</button></p>
    <template v-if="result && summary">
      <button type="button" class="streak-hero" :class="kind" :aria-label="`Open ${kind} streak details`" @click="details = true"><Flame class="streak-hero-watermark" :size="118" aria-hidden="true" /><span class="streak-hero-count"><StreakFlame :kind="kind" /><strong>{{ summary.current }}</strong><span>day {{ kind }} streak</span><ChevronRight :size="20" /></span><span class="streak-hero-caption">{{ summary.current ? 'Keep your fire alive.' : 'A little today. A brighter tomorrow.' }}</span><span class="streak-hero-progress"><i :style="{ width: `${summary.progress / 15 * 100}%` }"></i></span><span class="streak-hero-next">{{ summary.daysToNext }} active days to your next {{ summary.rewardEtb }} ETB gift</span></button>
      <StreakWeek :days="result.week" :kind="kind" :today="today" />
      <div class="streak-mini-stats"><span><Trophy :size="17" /><strong>{{ summary.best }}</strong> best</span><span><Snowflake :size="17" /><strong>{{ summary.freezes }}</strong> freezes</span><span><Gift :size="17" /><strong>{{ awarded }}</strong> ETB awarded</span></div>
      <button type="button" class="streak-details-link" @click="details = true">Your milestones & activity <ArrowRight :size="15" /></button>
      <p class="streak-card-note">Both activities light a Sunset Breeze flame. Gifts need originality review.</p>
    </template>
    <AppDialog v-if="details && result && summary" :label="`Your ${kind} streak`" @close="details = false">
      <div class="streak-modal-hero"><StreakFlame :kind="kind" /><div><strong>{{ summary.current }}</strong><span>active days</span></div><h2>{{ summary.current ? 'Your fire is still growing.' : 'Start a streak today.' }}</h2><p>{{ kind === 'login' ? 'Showing up is where every creative journey starts.' : 'One original release lights the next flame.' }}</p></div>
      <div class="streak-modal-panel"><StreakWeek :days="result.week" :kind="kind" :today="today" /><div class="streak-modal-stats"><span><Trophy :size="18" />Best <strong>{{ summary.best }}</strong></span><span><Snowflake :size="18" />Freezes <strong>{{ summary.freezes }}</strong></span></div><div class="streak-gift-progress"><p><span><Gift :size="17" />15-day gift · {{ summary.rewardEtb }} ETB</span><strong>{{ summary.daysToNext }} to go</strong></p><div><i :class="kind" :style="{ width: `${summary.progress / 15 * 100}%` }"></i></div><small>One extra freeze at every 30 active days. Protected days keep your run alive without adding points.</small></div></div>
      <RouterLink :to="kind === 'upload' ? '/publish' : '/'" class="primary-button streak-modal-cta" @click="details = false">{{ kind === 'upload' ? 'Publish something original' : 'Keep discovering' }}<ArrowRight :size="17" /></RouterLink>
      <details class="streak-month"><summary>Monthly activity</summary><div class="calendar-toolbar"><button type="button" class="icon-button" aria-label="Previous month" @click="move(-1)"><ChevronLeft :size="18" /></button><h3>{{ monthLabel }}</h3><button type="button" class="icon-button" aria-label="Next month" :disabled="month >= today.slice(0, 7)" @click="move(1)"><ChevronRight :size="18" /></button></div><div class="calendar-weekdays" aria-hidden="true"><span v-for="day in ['Mon','Tue','Wed','Thu','Fri','Sat','Sun']" :key="day">{{ day }}</span></div><div class="calendar-grid" role="list" aria-label="Daily creator activity"><span v-for="blank in offset" :key="`blank-${blank}`" aria-hidden="true"></span><div v-for="day in dayCount" :key="day" role="listitem" class="calendar-day" :class="[dayClass(day), { 'is-today': dayKey(day) === today }]" :aria-label="`${dayKey(day)}: ${dayLabel(day)}`" :title="dayLabel(day)"><time :datetime="dayKey(day)">{{ day }}</time><StreakFlame v-if="dayClass(day)" :kind="dayClass(day) || 'login'" /><Snowflake v-else-if="frozenDay(day)" :size="20" class="frozen-day" aria-hidden="true" /></div></div><p class="muted">Server-verified dates · Addis Ababa time</p></details>
      <div v-if="milestones.length" class="streak-milestones"><h3>Your milestones</h3><article v-for="item in milestones" :key="item.key"><div><strong>{{ item.kinds.length === 2 ? 'Sunset Breeze' : item.kinds[0] === 'login' ? 'Login streak' : 'Upload streak' }} · {{ item.amount }} ETB</strong><p>{{ item.start }} to {{ item.end }}</p></div><span>{{ item.status }}</span></article></div><p v-else class="muted">Every 15 active days brings another gift nomination. Your streak keeps going.</p>
      <div v-if="result.bonuses?.length" class="streak-milestones"><h3>Leaderboard bonuses</h3><article v-for="bonus in result.bonuses" :key="bonus.endDate"><strong>#{{ bonus.rank }} · +{{ bonus.amountEtb }} ETB</strong><span>{{ bonus.status === 'pending' ? 'Pending review' : bonus.status === 'awarded' ? 'Award recorded' : 'Not approved' }}</span></article></div><RouterLink to="/rewards-rules" class="streak-rules-link" @click="details = false">Read the full streak & leaderboard rules</RouterLink>
    </AppDialog>
  </section>
</template>
<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue';
import { ChevronLeft, ChevronRight, Trophy, Snowflake, Gift, ArrowRight, Flame } from 'lucide-vue-next';
import { useAuth } from '../composables/use-auth';
import { API_ORIGIN } from '../lib/graphql';
import StreakFlame from './StreakFlame.vue';
import StreakWeek from './StreakWeek.vue';
import AppDialog from './AppDialog.vue';
import { RouterLink } from 'vue-router';
type Milestone = { kind: string; startDate: string; endDate: string; amountEtb: number; status: string };
type Activity = { date: string; login: boolean; upload: boolean };
type Summary = { current: number; best: number; progress: number; daysToNext: number; freezes: number; frozenDates: string[]; rewardEtb: number };
type Calendar = { summaries: Record<'login' | 'upload', Summary>; week: (Activity & { loginFrozen?: boolean; uploadFrozen?: boolean })[]; bonuses: { rank: number; amountEtb: number; status: string; endDate: string }[]; today: string; month: string; days: Activity[]; loginStreak: number; uploadStreak: number; milestones: Milestone[] };
const { token } = useAuth();
const details = ref(false);
const kind = ref<'login' | 'upload'>('login');
const summary = computed(() => result.value?.summaries[kind.value]);
const awarded = computed(() => result.value?.milestones.filter((item) => item.status === 'awarded').reduce((sum, item) => sum + item.amountEtb, 0) || 0);
// Never derive today or the initial month from the device clock.
const today = ref('');
const month = ref('');
const result = ref<Calendar>();
const loading = ref(true);
const error = ref('');
let generation = 0;
let disposed = false;
let timer: ReturnType<typeof setInterval>;
const date = computed(() => new Date((month.value || '2000-01') + '-01T12:00:00Z'));
const monthLabel = computed(() => date.value.toLocaleDateString('en', { month: 'long', year: 'numeric', timeZone: 'UTC' }));
const offset = computed(() => (date.value.getUTCDay() + 6) % 7);
const dayCount = computed(() => new Date(Date.UTC(date.value.getUTCFullYear(), date.value.getUTCMonth() + 1, 0)).getUTCDate());
const days = computed(() => new Map(result.value?.days.map((day) => [day.date, day]) || []));
const dayKey = (day: number) => `${month.value}-${String(day).padStart(2, '0')}`;
function dayClass(day: number) { const activity = days.value.get(dayKey(day)); return activity?.login && activity.upload ? 'both' : activity?.upload ? 'upload' : activity?.login ? 'login' : ''; }
function frozenDay(day: number) { return result.value?.summaries[kind.value].frozenDates.includes(dayKey(day)); }
function dayLabel(day: number) { if (frozenDay(day) && !days.value.get(dayKey(day))?.[kind.value]) return 'Protected by a streak freeze'; return ({ both: 'Sunset Breeze: login and upload', login: 'Login', upload: 'Upload', '': 'No activity' })[dayClass(day)]; }
const milestones = computed(() => {
  const grouped = new Map<string, { key: string; start: string; end: string; amount: number; kinds: string[]; status: string; states: string[] }>();
  for (const item of result.value?.milestones || []) {
    const key = item.startDate + ':' + item.endDate;
    const group = grouped.get(key) || { key, start: item.startDate, end: item.endDate, amount: 0, kinds: [], status: '', states: [] };
    group.amount += item.amountEtb; group.kinds.push(item.kind); group.states.push(item.status);
    group.status = group.states.every((state) => state === 'awarded') ? 'Award recorded' : group.states.every((state) => state === 'rejected') ? 'Not approved' : group.states.every((state) => state === 'pending') ? 'Pending originality review' : 'Partially reviewed';
    grouped.set(key, group);
  }
  return [...grouped.values()];
});
async function load(checkIn: boolean) {
  const current = ++generation;
  loading.value = true; error.value = '';
  try {
    const response = await fetch(`${API_ORIGIN}/creator/streaks/${month.value ? `?month=${month.value}` : ''}`, { method: checkIn ? 'POST' : 'GET', headers: { Authorization: `Token ${token.value}` }, cache: 'no-store' });
    const data = await response.json().catch(() => null);
    if (!response.ok || !data?.summaries || !Array.isArray(data?.week) || !Array.isArray(data?.days) || !/^\d{4}-\d{2}-\d{2}$/.test(data?.today) || !/^\d{4}-\d{2}$/.test(data?.month)) throw new Error(data?.error || 'Your calendar is temporarily unavailable.');
    if (current !== generation || disposed) return;
    result.value = data; today.value = data.today; month.value = data.month;
  } catch (failure) { if (current === generation && !disposed) error.value = failure instanceof Error ? failure.message : 'Could not load your calendar.'; }
  finally { if (current === generation && !disposed) loading.value = false; }
}
function move(delta: number) { const value = date.value; value.setUTCMonth(value.getUTCMonth() + delta); month.value = value.toISOString().slice(0, 7); void load(false); }
function resume() { if (navigator.onLine && document.visibilityState === 'visible') void load(true); }
onMounted(() => { void load(true); window.addEventListener('focus', resume); window.addEventListener('online', resume); document.addEventListener('visibilitychange', resume); timer = setInterval(resume, 60_000); });
onUnmounted(() => { disposed = true; generation++; clearInterval(timer); window.removeEventListener('focus', resume); window.removeEventListener('online', resume); document.removeEventListener('visibilitychange', resume); });
</script>
