<template>
  <Teleport to="body"><div class="reward-dialog-overlay" @click.self="$emit('close')"><section ref="panel" class="reward-dialog" role="dialog" aria-modal="true" :aria-label="label" tabindex="-1"><button ref="closeButton" type="button" class="icon-button reward-dialog-close" :aria-label="`Close ${label}`" @click="$emit('close')"><X :size="20" /></button><slot /></section></div></Teleport>
</template>
<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue';
import { X } from 'lucide-vue-next';
defineProps<{ label: string }>();
const emit = defineEmits<{ close: [] }>();
const panel = ref<HTMLElement>();
const closeButton = ref<HTMLButtonElement>();
const opener = document.activeElement as HTMLElement | null;
function keys(event: KeyboardEvent) {
  if (event.key === 'Escape') { event.preventDefault(); event.stopImmediatePropagation(); emit('close'); }
  if (event.key !== 'Tab') return;
  const items = [...(panel.value?.querySelectorAll<HTMLElement>('button:not(:disabled),a[href],input,select,[tabindex="0"]') || [])];
  const first = items[0], last = items[items.length - 1];
  if (event.shiftKey && (document.activeElement === first || document.activeElement === panel.value)) { event.preventDefault(); last?.focus(); }
  else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
}
onMounted(() => { closeButton.value?.focus(); window.addEventListener('keydown', keys, true); });
onUnmounted(() => { window.removeEventListener('keydown', keys, true); if (opener?.isConnected) opener.focus({ preventScroll: true }); });
</script>
