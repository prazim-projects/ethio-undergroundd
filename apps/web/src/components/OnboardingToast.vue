<template>
  <Transition name="onboarding-step" mode="out-in" @after-enter="focusTitle">
    <section :key="step" class="onboarding-toast" role="dialog" aria-labelledby="onboarding-title" aria-describedby="onboarding-description">
      <div class="onboarding-topline"><span class="eyebrow">{{ creator ? 'YOUR CREATOR GUIDE' : 'YOUR UNDERGROUND GUIDE' }}</span><button type="button" class="icon-button" aria-label="Close welcome guide" @click="dismissOnboarding"><X :size="18" /></button></div>
      <div class="onboarding-art" aria-hidden="true"><component :is="current.icon" :size="34" /><span class="onboarding-spark onboarding-spark--one"></span><span class="onboarding-spark onboarding-spark--two"></span></div>
      <p class="onboarding-greeting">Welcome, {{ user.displayName }}.</p>
      <h2 id="onboarding-title" ref="heading" tabindex="-1">{{ current.title }}</h2>
      <p id="onboarding-description">{{ current.body }}</p>
      <div class="onboarding-progress" role="img" :aria-label="`Step ${step + 1} of ${steps.length}`"><span v-for="(_, index) in steps" :key="index" :class="{ active: index <= step }"></span></div>
      <div class="onboarding-controls"><button type="button" class="text-button" @click="step ? step-- : dismissOnboarding()">{{ step ? 'Back' : 'Skip guide' }}</button><button type="button" class="primary-button" @click="advance">{{ step === steps.length - 1 ? creator ? 'Create something' : 'Start exploring' : 'Next' }}<ArrowRight :size="16" /></button></div>
    </section>
  </Transition>
</template>
<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import { ArrowRight, AudioLines, Download, Flame, MessageCircle, Upload, UserRound, X } from 'lucide-vue-next';
import type { SessionUser } from '../lib/graphql';
import { useAuth } from '../composables/use-auth';
const props = defineProps<{ user: SessionUser }>();
const { dismissOnboarding } = useAuth();
const router = useRouter();
const step = ref(0);
const heading = ref<HTMLHeadingElement>();
const creator = computed(() => props.user.profileType === 'creator');
const steps = computed(() => [
  { icon: AudioLines, title: 'Find your frequency.', body: 'Discover independent music, poetry, photography, art, and film. Search by title, creator, or city and play or view what moves you.' },
  ...(creator.value ? [
    { icon: Upload, title: 'Make your first release.', body: 'Open Upload to publish your original work with a title and optional artwork. My works lets you edit your releases, visibility, and pricing.' },
    { icon: Flame, title: 'Keep your creative fire alive.', body: 'Your Home calendar tracks login and upload streaks using server-verified Addis Ababa dates. Orange fire is login, blue is upload, and both make Sunset Breeze. Every 15 active days earns a 300 ETB login or 600 ETB upload gift nomination. The top two in each 15-day league round get a 500 ETB bonus nomination. Every 30 active days unlocks a freeze for that streak. See Rewards & rules for details. Awards require admin originality review; they are not automatic payments.' },
  ] : []),
  { icon: MessageCircle, title: 'Be part of the conversation.', body: 'Tap the comment button beside Play to discuss a public release. Use Share to bring a friend into the conversation. You can remove your own comments.' },
  { icon: Download, title: 'Take your favorites offline.', body: 'Choose Save offline on a work, then open Offline to enjoy your saved files without a connection. Downloads belong to your account on this device; clearing app data removes them.' },
  { icon: UserRound, title: creator.value ? 'Your work. Your identity.' : 'Make yourself at home.', body: creator.value ? 'Add a profile image, bio, location, and creative disciplines in Profile. Your public creator page helps people discover your releases.' : 'Update your name and profile image in Profile. Want to publish your own work later? Switch your account type to Creator there.' },
]);
const current = computed(() => steps.value[step.value]);
const previousFocus = document.activeElement as HTMLElement | null;
function focusTitle() { void nextTick(() => heading.value?.focus({ preventScroll: true })); }
function escape(event: KeyboardEvent) { if (event.key === 'Escape') dismissOnboarding(); }
function advance() {
  if (step.value < steps.value.length - 1) step.value++;
  else { dismissOnboarding(); void router.push(creator.value ? '/publish' : '/'); }
}
watch(step, focusTitle, { flush: 'post' });
onMounted(() => { focusTitle(); window.addEventListener('keydown', escape); });
onUnmounted(() => { window.removeEventListener('keydown', escape); if (previousFocus?.isConnected) previousFocus.focus({ preventScroll: true }); });
</script>
