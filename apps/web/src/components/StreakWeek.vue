<template>
  <div class="streak-week" role="list" aria-label="Last seven days">
    <div v-for="day in days" :key="day.date" role="listitem" :aria-label="`${day.date}: ${label(day)}`"><span>{{ weekday(day.date) }}</span><span class="streak-week-dot" :class="{ 'is-today': day.date === today, active: day[kind], frozen: frozen(day) }"><StreakFlame v-if="day[kind]" :kind="day.login && day.upload ? 'both' : kind" /><Snowflake v-else-if="frozen(day)" :size="17" aria-hidden="true" /></span></div>
  </div>
</template>
<script setup lang="ts">
import { Snowflake } from 'lucide-vue-next';
import StreakFlame from './StreakFlame.vue';
type Day = { date: string; login: boolean; upload: boolean; loginFrozen?: boolean; uploadFrozen?: boolean };
const props = defineProps<{ days: Day[]; kind: 'login' | 'upload'; today: string }>();
const weekday = (value: string) => new Date(value + 'T12:00:00Z').toLocaleDateString('en', { weekday: 'narrow', timeZone: 'UTC' });
const frozen = (day: Day) => props.kind === 'login' ? day.loginFrozen : day.uploadFrozen;
const label = (day: Day) => day.login && day.upload ? 'Sunset Breeze: login and upload' : day[props.kind] ? props.kind : frozen(day) ? 'Protected by a streak freeze' : 'No activity';
</script>
