import axios from 'axios';

const apiBase = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';
export const tokenStore = {
  access: localStorage.getItem('access_token'),
  refresh: localStorage.getItem('refresh_token'),
};

export function saveTokens(tokens) {
  tokenStore.access = tokens.access;
  tokenStore.refresh = tokens.refresh;
  localStorage.setItem('access_token', tokens.access);
  localStorage.setItem('refresh_token', tokens.refresh);
}

export function clearTokens() {
  tokenStore.access = null;
  tokenStore.refresh = null;
  localStorage.removeItem('access_token');
  localStorage.removeItem('refresh_token');
}

export const api = axios.create({ baseURL: apiBase });

const logApiResponses = import.meta.env.DEV;
function safeLogValue(value, key = '') {
  if (/(authorization|token|password|secret|api.?key|cookie|email|phone|first.?name|last.?name)/i.test(key)) return '[redacted]';
  if (Array.isArray(value)) return value.map(item => safeLogValue(item));
  if (value && typeof value === 'object') {
    return Object.fromEntries(Object.entries(value).map(([childKey, childValue]) => [childKey, safeLogValue(childValue, childKey)]));
  }
  return value;
}

function logApiResponse(response) {
  if (!logApiResponses) return;
  const config = response.config || {};
  const url = `${config.baseURL || ''}${config.url || ''}`;
  const headers = response.headers?.toJSON?.() || response.headers || {};
  console.groupCollapsed(`[API ${response.status}] ${(config.method || 'GET').toUpperCase()} ${url}`);
  console.log('Response headers:', safeLogValue(headers));
  console.log('Response body:', safeLogValue(response.data));
  console.groupEnd();
}

function logApiError(error) {
  if (!logApiResponses) return;
  const config = error.config || {};
  const url = `${config.baseURL || ''}${config.url || ''}`;
  const response = error.response;
  console.groupCollapsed(`[API ${response?.status ?? 'NO RESPONSE'}] ${(config.method || 'GET').toUpperCase()} ${url}`);
  if (response) {
    console.log('Response headers:', safeLogValue(response.headers?.toJSON?.() || response.headers || {}));
    console.log('Response body:', safeLogValue(response.data));
  } else {
    console.log('No HTTP response: network, CORS, timeout, or connection failure.');
    console.log('Error:', error.code || error.message);
  }
  console.groupEnd();
}

api.interceptors.request.use(config => {
  if (tokenStore.access) config.headers.Authorization = `Bearer ${tokenStore.access}`;
  return config;
});

let refreshRequest;
api.interceptors.response.use(response => {
  logApiResponse(response);
  return response;
}, async error => {
  logApiError(error);
  const request = error.config;
  if (error.response?.status !== 401 || !request || request._retried || !tokenStore.refresh || /\/api\/auth\/(login|register|refresh|logout)\//.test(request.url || '')) {
    return Promise.reject(error);
  }
  request._retried = true;
  try {
    refreshRequest ||= axios.post(`${apiBase}/api/auth/refresh/`, { refresh: tokenStore.refresh })
      .then(response => { logApiResponse(response); saveTokens(response.data); return response.data.access; })
      .catch(refreshError => { logApiError(refreshError); throw refreshError; })
      .finally(() => { refreshRequest = null; });
    const access = await refreshRequest;
    request.headers.Authorization = `Bearer ${access}`;
    return api(request);
  } catch (refreshError) {
    clearTokens();
    window.dispatchEvent(new Event('auth:expired'));
    delete request.headers.Authorization;
    return api(request);
  }
});
