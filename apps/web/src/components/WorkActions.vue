<template>
  <div class="work-actions" role="group" :aria-label="`Actions for ${work.title}`">
    <button type="button" class="icon-button" :aria-label="`${audio ? 'Play' : 'View'} ${work.title}`" @click="$emit('open', work)"><Play v-if="audio" :size="18" /><Eye v-else :size="18" /></button>
    <RouterLink class="icon-button" :to="`/works/work-${work.id}#comments`" :aria-label="`Comment on ${work.title}`" title="Comment"><MessageCircle :size="18" /></RouterLink>
    <button type="button" class="icon-button" :aria-label="`Share ${work.title}`" title="Share" @click="$emit('share', work)"><Share2 :size="18" /></button>
  </div>
</template>
<script setup lang="ts">
import { computed } from 'vue';
import { RouterLink } from 'vue-router';
import { Play, Eye, MessageCircle, Share2 } from 'lucide-vue-next';
import { mediaKind } from '../lib/media';
import type { CreativeWork } from '../composables/use-catalog';
const props = defineProps<{ work: CreativeWork }>();
const audio = computed(() => mediaKind(props.work.file) === 'audio');
defineEmits<{ open: [work: CreativeWork]; share: [work: CreativeWork] }>();
</script>
