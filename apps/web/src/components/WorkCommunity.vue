<template>
  <section class="work-community" aria-label="Share and discuss this release">
    <div class="community-share">
      <div><p class="eyebrow">PASS IT ON</p><h2>Share this release</h2><p>Bring someone new into the conversation.</p></div>
      <div class="community-share__links">
        <a :href="`https://www.facebook.com/sharer/sharer.php?u=${encodedUrl}`" target="_blank" rel="noopener noreferrer" aria-label="Share on Facebook">Facebook</a>
        <a :href="`https://twitter.com/intent/tweet?url=${encodedUrl}&text=${encodedTitle}`" target="_blank" rel="noopener noreferrer" aria-label="Share on X">X</a>
        <a :href="`https://t.me/share/url?url=${encodedUrl}&text=${encodedTitle}`" target="_blank" rel="noopener noreferrer" aria-label="Share on Telegram">Telegram</a>
        <a :href="`https://api.whatsapp.com/send?text=${encodedTitle}%20${encodedUrl}`" target="_blank" rel="noopener noreferrer" aria-label="Share on WhatsApp">WhatsApp</a>
        <button class="secondary-button" type="button" @click="copyLink"><Link2 :size="15" />{{ copied ? 'Copied!' : 'Copy link' }}</button>
      </div>
      <p v-if="shareError" role="alert" class="form-error">{{ shareError }}</p>
    </div>
    <div id="comments" class="community-comments" tabindex="-1">
      <div class="section-heading"><h2>Conversation</h2><span v-if="total !== null">{{ total }} {{ total === 1 ? 'comment' : 'comments' }}</span></div>
      <form v-if="isAuthenticated" class="comment-form" @submit.prevent="submit">
        <label :for="`comment-${work.id}`">Add your voice</label>
        <textarea :id="`comment-${work.id}`" v-model="draft" maxlength="1000" rows="3" placeholder="What did this release make you think or feel?" required></textarea>
        <div><small>{{ draft.length }}/1000</small><button class="primary-button" type="submit" :disabled="posting || !draft.trim()">{{ posting ? 'Posting...' : 'Post comment' }}</button></div>
      </form>
      <p v-else class="comment-signin">Want to join in? <RouterLink to="/profile">Sign in or create an account</RouterLink> to comment.</p>
      <p v-if="error" role="alert" class="form-error">{{ error }} <button type="button" class="text-button" @click="load(1)">Try again</button></p>
      <p v-if="loading" role="status" class="muted">Loading comments...</p>
      <p v-else-if="!comments.length && !error" class="muted">No comments yet. Start the conversation.</p>
      <ol v-if="comments.length" class="comment-list">
        <li v-for="comment in comments" :key="comment.id" class="comment-card">
          <div><strong>{{ comment.author }}</strong><time :datetime="comment.createdAt">{{ dateLabel(comment.createdAt) }}</time><button v-if="comment.isOwn" type="button" class="text-button" :disabled="deleting === comment.id" @click="remove(comment.id)">Remove</button></div>
          <p>{{ comment.body }}</p>
        </li>
      </ol>
      <button v-if="hasMore && !loading" type="button" class="secondary-button" @click="load(page + 1)">Load more comments</button>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { RouterLink } from 'vue-router';
import { Link2 } from 'lucide-vue-next';
import { useAuth } from '../composables/use-auth';
import type { CreativeWork } from '../composables/use-catalog';
import { addWorkComment, getWorkComments, removeWorkComment, type WorkComment } from '../lib/graphql';
import { publicWorkUrl } from '../lib/deployment';

const props = defineProps<{ work: CreativeWork }>();
const { token, isAuthenticated } = useAuth();
const url = computed(() => publicWorkUrl(props.work.id));
const encodedUrl = computed(() => encodeURIComponent(url.value));
const encodedTitle = computed(() => encodeURIComponent(props.work.title));
const comments = ref<WorkComment[]>([]);
const total = ref<number | null>(null);
const page = ref(1);
const hasMore = ref(false);
const loading = ref(false);
const posting = ref(false);
const deleting = ref<number | null>(null);
const draft = ref('');
const error = ref('');
const shareError = ref('');
const copied = ref(false);
let generation = 0;

async function load(nextPage: number) {
  const current = ++generation;
  loading.value = true;
  error.value = '';
  try {
    const result = await getWorkComments(props.work.id, nextPage, token.value);
    if (current !== generation) return;
    comments.value = nextPage === 1 ? result.comments : [...comments.value, ...result.comments];
    total.value = result.total;
    page.value = result.page;
    hasMore.value = result.hasMore;
  } catch (reason) {
    if (current === generation) error.value = reason instanceof Error ? reason.message : 'Comments are unavailable.';
  } finally {
    if (current === generation) loading.value = false;
  }
}

watch(() => [props.work.id, token.value], () => {
  ++generation;
  comments.value = [];
  total.value = null;
  page.value = 1;
  hasMore.value = false;
  draft.value = '';
  void load(1);
}, { immediate: true });

async function submit() {
  const body = draft.value.trim();
  if (!body || posting.value || !token.value) return;
  posting.value = true;
  error.value = '';
  try {
    await addWorkComment(props.work.id, body, token.value);
    draft.value = '';
    await load(1);
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : 'Could not post comment.';
  } finally { posting.value = false; }
}

async function remove(commentId: number) {
  if (deleting.value || !token.value) return;
  deleting.value = commentId;
  error.value = '';
  try {
    await removeWorkComment(props.work.id, commentId, token.value);
    await load(1);
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : 'Could not remove comment.';
  } finally { deleting.value = null; }
}

async function copyLink() {
  try {
    await navigator.clipboard.writeText(url.value);
    copied.value = true;
    shareError.value = '';
    setTimeout(() => { copied.value = false; }, 2500);
  } catch { shareError.value = 'Could not copy the link. Use a share option above.'; }
}

function dateLabel(value: string) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value));
}
</script>
