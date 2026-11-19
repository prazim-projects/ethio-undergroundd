<template>
  <section class="leaderboard-card" aria-labelledby="leaderboard-title">
    <RouterLink v-if="compact" to="/leaderboard" class="league-banner"><span><span class="eyebrow">CREATOR LEAGUE · 15 DAYS</span><h2 id="leaderboard-title">Keep creating.<br />Climb together.</h2></span><Trophy :size="62" aria-hidden="true" /><ArrowUpRight :size="20" /></RouterLink>
    <div v-else class="league-banner"><span><span class="eyebrow">CREATOR LEAGUE · 15 DAYS</span><h2 id="leaderboard-title">Every day counts.</h2></span><Trophy :size="62" aria-hidden="true" /></div>
    <div class="league-body">
      <div v-if="result" class="league-countdown"><span>Round closes in</span><strong>{{ countdown }}</strong><small>{{ result.startDate }} to {{ result.endDate }} · Addis Ababa</small></div>
      <p class="league-prize"><Gift :size="17" /><span>Top two creators: <strong>+500 ETB each</strong><small>Pending originality review</small></span></p>
      <p v-if="loading && !result" role="status" class="muted">Loading creator rankings...</p>
      <p v-if="error" role="alert" class="form-error">{{ error }} <button type="button" class="text-button" @click="load">Retry rankings</button></p>
      <ol v-if="result?.entries.length" class="league-list"><li v-for="entry in visible" :key="entry.publicId" :class="{ 'is-you': entry.username === user?.username }"><span class="league-rank" :class="{ 'league-medal': entry.rank <= 2 }">{{ entry.rank === 1 ? '🥇' : entry.rank === 2 ? '🥈' : entry.rank }}</span><RouterLink :to="creatorProfilePath(entry.publicId)" class="league-person"><img v-if="entry.avatar" :src="mediaUrl(entry.avatar)" alt="" /><span v-else class="league-avatar" aria-hidden="true">{{ entry.displayName.slice(0, 2).toUpperCase() }}</span><span><strong>{{ entry.displayName }}</strong><small>{{ entry.loginDays }} login · {{ entry.uploadDays }} upload days</small></span></RouterLink><strong class="league-score">{{ entry.score }}<small>points</small></strong></li></ol>
      <p v-else-if="result" class="league-empty">A fresh round, a fresh start.<br />Log in and publish to join the board.</p>
      <div class="league-links"><RouterLink v-if="compact" to="/leaderboard">Full leaderboard <ArrowUpRight :size="14" /></RouterLink><RouterLink to="/rewards-rules">Rewards & rules</RouterLink></div>
      <div v-if="!compact && result?.lastRound" class="league-previous"><h3>Last round</h3><p class="muted">{{ result.lastRound.startDate }} to {{ result.lastRound.endDate }}</p><p v-for="winner in result.lastRound.winners" :key="winner.rank"><strong>#{{ winner.rank }} {{ winner.displayName }}</strong> · {{ winner.amountEtb }} ETB · {{ winner.status === 'pending' ? 'Pending originality review' : winner.status === 'awarded' ? 'Award recorded' : 'Not approved' }}</p></div>
    </div>
  </section>
</template>
<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue';
import { RouterLink } from 'vue-router';
import { ArrowUpRight, Gift, Trophy } from 'lucide-vue-next';
import { API_ORIGIN, creatorProfilePath, mediaUrl } from '../lib/graphql';
import { useAuth } from '../composables/use-auth';
type Entry = { rank: number; publicId: string; username: string; displayName: string; avatar: string; score: number; loginDays: number; uploadDays: number };
type Winner = { rank: number; displayName: string; score: number; amountEtb: number; status: string };
type Board = { startDate: string; endDate: string; secondsRemaining: number; entries: Entry[]; lastRound?: { startDate: string; endDate: string; winners: Winner[] } };
const props = defineProps<{ compact?: boolean }>();
const { user } = useAuth();
const result = ref<Board>();
const error = ref('');
const loading = ref(false);
const remaining = ref(0);
let initialSeconds = 0, receivedAt = 0, disposed = false;
let timer: ReturnType<typeof setInterval>;
const visible = computed(() => props.compact ? result.value?.entries.slice(0, 3) : result.value?.entries);
const countdown = computed(() => { const seconds = remaining.value; return `${Math.floor(seconds / 86400)}d ${String(Math.floor(seconds / 3600) % 24).padStart(2, '0')}h ${String(Math.floor(seconds / 60) % 60).padStart(2, '0')}m ${String(seconds % 60).padStart(2, '0')}s`; });
async function load() {
  if (loading.value || disposed || !navigator.onLine) return;
  loading.value = true; error.value = '';
  try {
    const response = await fetch(`${API_ORIGIN}/leaderboard/`, { cache: 'no-store' });
    const data = await response.json().catch(() => null);
    if (!response.ok || !Array.isArray(data?.entries) || !Number.isFinite(data?.secondsRemaining)) throw new Error('Rankings are temporarily unavailable.');
    if (disposed) return;
    result.value = data; initialSeconds = Math.max(0, data.secondsRemaining); receivedAt = performance.now(); remaining.value = initialSeconds;
  } catch (failure) { if (!disposed) error.value = failure instanceof Error ? failure.message : 'Could not load rankings.'; }
  finally { loading.value = false; }
}
function resume() { if (document.visibilityState === 'visible') void load(); }
onMounted(() => { void load(); window.addEventListener('focus', resume); window.addEventListener('online', resume); document.addEventListener('visibilitychange', resume); timer = setInterval(() => { if (!result.value) return; remaining.value = Math.max(0, initialSeconds - Math.floor((performance.now() - receivedAt) / 1000)); if (!remaining.value) void load(); }, 1000); });
onUnmounted(() => { disposed = true; clearInterval(timer); window.removeEventListener('focus', resume); window.removeEventListener('online', resume); document.removeEventListener('visibilitychange', resume); });
</script>
