<template>
  <svg class="streak-flame" :class="`streak-flame--${kind}`" viewBox="0 0 40 48" fill="none" aria-hidden="true" focusable="false">
    <defs><linearGradient :id="gradientId" x1="8" y1="3" x2="32" y2="45" gradientUnits="userSpaceOnUse"><stop offset="0.12" stop-color="#f48623" /><stop offset="0.46" stop-color="#d9797e" /><stop offset="0.7" stop-color="#377fd1" /><stop offset="1" stop-color="#175cad" /></linearGradient></defs>
    <path :fill="kind === 'both' ? `url(#${gradientId})` : kind === 'upload' ? '#2476cb' : '#e56714'" d="M23 2c2 10-9 14-7 23-4-2-5-6-4-10C5 22 2 28 4 35c2 8 8 12 16 12s15-5 16-13c2-10-5-18-8-21 1 6-1 8-3 10 0-7 3-12-2-21Z" />
    <path fill="#fff" opacity=".48" d="M21 24c0 7-7 9-6 14 0 4 3 6 6 6 5 0 8-4 7-8-1-4-4-5-4-8-1 3-2 4-3 5 1-4 1-6 0-9Z" />
  </svg>
</template>
<script setup lang="ts">
import { getCurrentInstance } from 'vue';
defineProps<{ kind: 'login' | 'upload' | 'both' }>();
const gradientId = `sunset-flame-${getCurrentInstance()!.uid}`;
</script>
