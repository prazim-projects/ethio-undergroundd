<template>
  <section class="auth-panel password-recovery" aria-labelledby="recovery-heading">
    <h2 id="recovery-heading">{{ isReset ? 'Choose a new password.' : 'Forgot your password?' }}</h2>
    <template v-if="success">
      <p class="notice" role="status">{{ success }}</p>
      <p v-if="!isReset" class="auth-panel__signed-in">Check your inbox and spam folder. If the email does not arrive, wait a minute before trying again.</p>
    </template>
    <template v-else-if="isReset && !hasCredentials">
      <p class="form-error" role="alert">This password reset link is incomplete. Request a new link to continue.</p>
      <RouterLink to="/forgot-password" class="primary-button">Request a new link</RouterLink>
    </template>
    <form v-else class="auth-panel__form" @submit.prevent="submit">
      <p class="auth-panel__signed-in">{{ isReset ? 'Use at least 8 characters. Avoid common passwords or a password similar to your account details.' : 'Enter the email address you used for your account. We will send you a link to reset your password.' }}</p>
      <template v-if="isReset">
        <label for="new-password">New password</label>
        <input id="new-password" v-model="password" required type="password" autocomplete="new-password" minlength="8" :disabled="loading" />
        <label for="confirm-new-password">Confirm new password</label>
        <input id="confirm-new-password" v-model="confirmation" required type="password" autocomplete="new-password" minlength="8" :disabled="loading" :aria-invalid="mismatch" :aria-describedby="mismatch ? 'password-mismatch' : undefined" />
        <p v-if="mismatch" id="password-mismatch" class="form-error" role="alert">Passwords must match.</p>
      </template>
      <template v-else>
        <label for="recovery-email">Email address</label>
        <input id="recovery-email" v-model="email" required type="email" autocomplete="email" maxlength="254" :disabled="loading" />
      </template>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      <button type="submit" class="primary-button" :disabled="loading || mismatch">{{ loading ? 'Working...' : isReset ? 'Reset password' : 'Send reset link' }}</button>
      <RouterLink v-if="isReset && error" to="/forgot-password" class="text-button">Request a new link</RouterLink>
    </form>
    <button v-if="success && !isReset" type="button" class="text-button" @click="success = ''">Try another email</button>
    <RouterLink to="/profile" class="text-button recovery-back">Back to sign in</RouterLink>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { requestPasswordReset, resetPassword } from '../lib/graphql';
import { useAuth } from '../composables/use-auth';

const route = useRoute();
const router = useRouter();
const { logout } = useAuth();
const isReset = route.path === '/reset-password';
// Credentials stay in the fragment, never in page requests, query caches, or local storage.
const credentials = new URLSearchParams(route.hash.slice(1));
const uid = credentials.get('uid') || '';
const token = credentials.get('token') || '';
const hasCredentials = Boolean(uid && token);
const email = ref('');
const password = ref('');
const confirmation = ref('');
const loading = ref(false);
const error = ref('');
const success = ref('');
const mismatch = computed(() => isReset && confirmation.value.length > 0 && password.value !== confirmation.value);

async function submit() {
  if (loading.value || mismatch.value) return;
  loading.value = true;
  error.value = '';
  try {
    const result = isReset
      ? await resetPassword(uid, token, password.value, confirmation.value)
      : await requestPasswordReset(email.value.trim());
    success.value = result.message;
    password.value = confirmation.value = '';
    if (isReset) {
      logout();
      await router.replace({ path: '/reset-password', hash: '' });
    }
  } catch (failure) {
    error.value = failure instanceof Error ? failure.message : 'Password recovery is unavailable. Please try again.';
  } finally {
    loading.value = false;
  }
}
</script>
