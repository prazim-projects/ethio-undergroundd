import { computed, ref } from "vue";
import { signIn, signInWithGoogle, signUp, startFaydaSignIn, updateProfile, type SessionUser, type SignUpPayload } from "../lib/graphql";
import { clearManagedWorksCache } from "../lib/graphql";

const token = ref(localStorage.getItem("underground_token") ?? "");
function storedUser(): SessionUser | null {
  try { return JSON.parse(localStorage.getItem("underground_user") ?? "null"); }
  catch { localStorage.removeItem("underground_user"); return null; }
}
const user = ref<SessionUser | null>(storedUser());
const ONBOARDING_KEY = 'underground_onboarding_pending';
function pendingWelcome(): SessionUser | null {
  try {
    const saved = JSON.parse(localStorage.getItem(ONBOARDING_KEY) || 'null');
    return saved?.id === user.value?.id && saved?.profileType === user.value?.profileType ? user.value : null;
  } catch { return null; }
}
const onboardingUser = ref<SessionUser | null>(pendingWelcome());
function welcome(nextUser: SessionUser) {
  onboardingUser.value = nextUser;
  try { localStorage.setItem(ONBOARDING_KEY, JSON.stringify({ id: nextUser.id, profileType: nextUser.profileType })); } catch { /* The tour still works in this session. */ }
}
function dismissOnboarding() {
  onboardingUser.value = null;
  try { localStorage.removeItem(ONBOARDING_KEY); } catch { /* Optional persistence. */ }
}

export function useAuth() {
  const isAuthenticated = computed(() => Boolean(token.value));

  function saveSession(nextToken: string, nextUser: SessionUser, showOnboarding = false) {
    dismissOnboarding();
    clearManagedWorksCache();
    token.value = nextToken;
    user.value = nextUser;
    localStorage.setItem("underground_token", nextToken);
    localStorage.setItem("underground_user", JSON.stringify(nextUser));
    if (showOnboarding) welcome(nextUser);
  }

  async function register(payload: SignUpPayload) {
    const session = await signUp(payload);
    saveSession(session.token, session.user, true);
  }

  async function login(identifier: string, password: string) {
    const session = await signIn(identifier, password);
    saveSession(session.token, session.user, session.showOnboarding);
  }

  async function loginWithGoogle(credential: string, clientId: string) {
    const session = await signInWithGoogle(credential, clientId);
    saveSession(session.token, session.user, session.showOnboarding);
  }

  async function loginWithFayda() {
    const response = await startFaydaSignIn();
    window.location.href = response.authorizationUrl;
  }

  function logout() {
    dismissOnboarding();
    clearManagedWorksCache();
    token.value = "";
    user.value = null;
    localStorage.removeItem("underground_token");
    localStorage.removeItem("underground_user");
  }

  async function saveProfile(formData: FormData) {
    const sessionToken = token.value;
    const response = await updateProfile(sessionToken, formData);
    if (token.value !== sessionToken) return;
    user.value = response.user;
    localStorage.setItem("underground_user", JSON.stringify(response.user));
    if (response.showOnboarding) welcome(response.user);
  }

  return { token, user, isAuthenticated, register, login, loginWithGoogle, loginWithFayda, logout, saveProfile, onboardingUser, dismissOnboarding };
}
