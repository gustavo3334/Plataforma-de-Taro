(() => {
  'use strict';

  const API_BASE_URL = window.KELI_API_URL || '/api/v1';
  const STORAGE = {
    access: 'keli_access_token',
    refresh: 'keli_refresh_token',
    user: 'keli_api_user'
  };

  const auth = {
    get accessToken() { return localStorage.getItem(STORAGE.access); },
    get refreshToken() { return localStorage.getItem(STORAGE.refresh); },
    get user() {
      try { return JSON.parse(localStorage.getItem(STORAGE.user) || 'null'); }
      catch { return null; }
    },
    save(tokens) {
      localStorage.setItem(STORAGE.access, tokens.access_token);
      localStorage.setItem(STORAGE.refresh, tokens.refresh_token);
      localStorage.setItem(STORAGE.user, JSON.stringify(tokens.user));
    },
    saveUser(user) { localStorage.setItem(STORAGE.user, JSON.stringify(user)); },
    clear() {
      Object.values(STORAGE).forEach(key => localStorage.removeItem(key));
    }
  };

  async function parseResponse(response) {
    if (response.status === 204) return null;
    const text = await response.text();
    if (!text) return null;
    try { return JSON.parse(text); }
    catch { return { detail: text }; }
  }

  async function refreshSession() {
    if (!auth.refreshToken) throw new Error('Sessão expirada');
    const response = await fetch(`${API_BASE_URL}/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: auth.refreshToken })
    });
    const data = await parseResponse(response);
    if (!response.ok) {
      auth.clear();
      throw new Error(data?.detail || 'Sessão expirada');
    }
    auth.save(data);
    return data.access_token;
  }

  async function request(path, options = {}, retry = true) {
    const headers = new Headers(options.headers || {});
    const body = options.body;
    if (!(body instanceof FormData) && body != null && !headers.has('Content-Type')) {
      headers.set('Content-Type', 'application/json');
    }
    if (auth.accessToken) headers.set('Authorization', `Bearer ${auth.accessToken}`);
    headers.set('Accept', 'application/json');

    let response;
    try {
      response = await fetch(`${API_BASE_URL}${path}`, { ...options, headers });
    } catch (error) {
      const wrapped = new Error('Servidor indisponível. Inicie o backend e tente novamente.');
      wrapped.cause = error;
      wrapped.offline = true;
      throw wrapped;
    }

    if (response.status === 401 && retry && auth.refreshToken && !path.includes('/auth/refresh')) {
      await refreshSession();
      return request(path, options, false);
    }

    const data = await parseResponse(response);
    if (!response.ok) {
      const error = new Error(data?.detail || data?.message || 'Erro ao comunicar com o servidor');
      error.status = response.status;
      error.data = data;
      throw error;
    }
    return data;
  }

  const api = {
    baseUrl: API_BASE_URL,
    auth,
    request,
    readiness: () => request('/system/readiness'),
    frontendConfig: () => request('/system/frontend-config'),
    register: payload => request('/auth/register', { method: 'POST', body: JSON.stringify(payload) }),
    async login(identifier, password) {
      const tokens = await request('/auth/login', { method: 'POST', body: JSON.stringify({ identifier, password }) });
      auth.save(tokens);
      return tokens;
    },
    async socialLogin(provider, idToken, name) {
      const tokens = await request('/auth/social', { method: 'POST', body: JSON.stringify({ provider, id_token: idToken, name }) });
      auth.save(tokens);
      return tokens;
    },
    async logout() {
      try {
        if (auth.refreshToken) await request('/auth/logout', { method: 'POST', body: JSON.stringify({ refresh_token: auth.refreshToken }) }, false);
      } finally { auth.clear(); }
    },
    me: () => request('/auth/me'),
    forgotPassword: email => request('/auth/forgot-password', { method: 'POST', body: JSON.stringify({ email }) }),
    resetPassword: (token, newPassword) => request('/auth/reset-password', { method: 'POST', body: JSON.stringify({ token, new_password: newPassword }) }),
    verifyEmail: token => request('/auth/verify-email', { method: 'POST', body: JSON.stringify({ token }) }),
    resendVerification: () => request('/auth/resend-verification', { method: 'POST' }),
    updateProfile: payload => request('/users/me', { method: 'PATCH', body: JSON.stringify(payload) }),
    changePassword: payload => request('/users/me/change-password', { method: 'POST', body: JSON.stringify(payload) }),
    deleteAccount: () => request('/users/me', { method: 'DELETE' }),

    dailyToday: () => request('/daily/today'),
    revealEnergy: () => request('/daily/energy', { method: 'POST' }),
    askDaily: question => request('/daily/question', { method: 'POST', body: JSON.stringify({ question }) }),

    services: () => request('/services'),
    service: id => request(`/services/${encodeURIComponent(id)}`),
    createOrder: payload => request('/orders', { method: 'POST', body: JSON.stringify(payload) }),
    myOrders: () => request('/orders/me'),
    order: id => request(`/orders/me/${encodeURIComponent(id)}`),
    adminOrders: () => request('/orders/admin/all'),
    adminOrderStatus: (id, status, adminNotes = null) => request(`/orders/admin/${encodeURIComponent(id)}/status`, { method: 'PATCH', body: JSON.stringify({ status, admin_notes: adminNotes }) }),
    adminOrderResponse: (id, payload) => request(`/orders/admin/${encodeURIComponent(id)}/response`, { method: 'PATCH', body: JSON.stringify(payload) }),

    checkout: (payload, idempotencyKey = crypto.randomUUID()) => request('/payments/checkout', { method: 'POST', headers: { 'Idempotency-Key': idempotencyKey }, body: JSON.stringify(payload) }),
    approveDevPayment: id => request(`/payments/dev/${encodeURIComponent(id)}/approve`, { method: 'POST' }),
    myPayments: () => request('/payments/me'),
    subscriptions: () => request('/payments/subscriptions/me'),
    cancelSubscription: () => request('/payments/subscriptions/me/cancel', { method: 'POST' }),

    availability: (date, serviceId) => request(`/appointments/availability?appointment_date=${encodeURIComponent(date)}&service_id=${encodeURIComponent(serviceId)}`),
    createAppointment: payload => request('/appointments', { method: 'POST', body: JSON.stringify(payload) }),
    myAppointments: () => request('/appointments/me'),
    cancelAppointment: id => request(`/appointments/me/${encodeURIComponent(id)}`, { method: 'DELETE' }),
    adminAppointments: () => request('/appointments/admin/all'),

    tarotReading: payload => request('/tarot/readings', { method: 'POST', body: JSON.stringify(payload) }),
    tarotReadings: () => request('/tarot/readings'),
    favoriteReading: id => request(`/tarot/readings/${encodeURIComponent(id)}/favorite`, { method: 'PATCH' }),

    createConversation: title => request('/ai/conversations', { method: 'POST', body: JSON.stringify({ title }) }),
    conversations: () => request('/ai/conversations'),
    messages: id => request(`/ai/conversations/${encodeURIComponent(id)}/messages`),
    sendMessage: (id, message) => request(`/ai/conversations/${encodeURIComponent(id)}/messages`, { method: 'POST', body: JSON.stringify({ message }) }),
    deleteConversation: id => request(`/ai/conversations/${encodeURIComponent(id)}`, { method: 'DELETE' }),

    contents: () => request('/contents'),
    content: id => request(`/contents/${encodeURIComponent(id)}`),
    adminCreateContent: payload => request('/contents/admin', { method: 'POST', body: JSON.stringify(payload) }),
    async adminPublishContentWithFile(formData) {
      const file = formData.get('file');
      if (!(file instanceof File)) throw new Error('Arquivo inválido.');
      const asset = await api.uploadFile(file, 'content', false);
      const suffix = (file.name.split('.').pop() || '').toLowerCase();
      const contentType = ['mp4','mov','webm'].includes(suffix) ? 'video' : ['mp3','wav','m4a'].includes(suffix) ? 'audio' : suffix === 'pdf' ? 'pdf' : 'image';
      return api.adminCreateContent({
        title: String(formData.get('title') || ''),
        description: String(formData.get('description') || ''),
        category: String(formData.get('category') || 'Conteúdo'),
        content_type: contentType,
        access_level: String(formData.get('access_level') || 'free'),
        price_cents: Number(formData.get('price_cents') || 0),
        file_url: asset.storage_reference || asset.public_url,
        thumbnail_url: null,
        status: 'published',
        is_featured: String(formData.get('is_featured') || 'false') === 'true'
      });
    },
    adminUpdateContent: (id, payload) => request(`/contents/admin/${encodeURIComponent(id)}`, { method: 'PATCH', body: JSON.stringify(payload) }),
    adminDeleteContent: id => request(`/contents/admin/${encodeURIComponent(id)}`, { method: 'DELETE' }),
    contentProgress: () => request('/content-progress'),
    updateContentProgress: (id, payload) => request(`/content-progress/${encodeURIComponent(id)}`, { method: 'PUT', body: JSON.stringify(payload) }),

    feed: () => request('/community/feed'),
    createPost: payload => request('/community/posts', { method: 'POST', body: JSON.stringify(payload) }),
    likePost: id => request(`/community/posts/${encodeURIComponent(id)}/like`, { method: 'POST' }),
    comments: id => request(`/community/posts/${encodeURIComponent(id)}/comments`),
    comment: (id, text) => request(`/community/posts/${encodeURIComponent(id)}/comments`, { method: 'POST', body: JSON.stringify({ text }) }),

    notifications: () => request('/notifications'),
    readNotification: id => request(`/notifications/${encodeURIComponent(id)}/read`, { method: 'PATCH' }),
    readAllNotifications: () => request('/notifications/read-all', { method: 'POST' }),
    adminBroadcast: payload => request('/admin/notifications/broadcast', { method: 'POST', body: JSON.stringify(payload) }),

    gameProgress: () => request('/games/progress'),
    playGame: payload => request('/games/play', { method: 'POST', body: JSON.stringify(payload) }),
    gameHistory: () => request('/games/history'),
    wallet: () => request('/wallet/me'),

    activeLive: () => request('/live/active'),
    liveHistory: () => request('/live/history'),
    createLive: payload => request('/live/admin', { method: 'POST', body: JSON.stringify(payload) }),
    startLive: id => request(`/live/admin/${encodeURIComponent(id)}/start`, { method: 'POST' }),
    endLive: id => request(`/live/admin/${encodeURIComponent(id)}/end`, { method: 'POST' }),
    joinLive: id => request(`/live/${encodeURIComponent(id)}/join`, { method: 'POST' }),
    requestSpeak: id => request(`/live/${encodeURIComponent(id)}/request-speak`, { method: 'POST' }),
    speakRequests: id => request(`/live/admin/${encodeURIComponent(id)}/speak-requests`),
    decideSpeak: (id, approved) => request(`/live/admin/speak-requests/${encodeURIComponent(id)}`, { method: 'PATCH', body: JSON.stringify({ approved }) }),
    likeLive: id => request(`/live/${encodeURIComponent(id)}/like`, { method: 'POST' }),

    adminDashboard: () => request('/admin/dashboard'),
    adminUsers: () => request('/admin/users'),
    adminUpdateUser: (id, payload) => request(`/admin/users/${encodeURIComponent(id)}`, { method: 'PATCH', body: JSON.stringify(payload) }),

    async uploadFile(file, purpose = 'general', isPublic = false) {
      const config = await api.frontendConfig().catch(() => ({ storage_provider: 'local' }));
      if (config.storage_provider !== 's3') {
        const form = new FormData();
        form.append('purpose', purpose);
        form.append('is_public', String(isPublic));
        form.append('file', file);
        const asset = await request('/files/upload', { method: 'POST', body: form });
        return { ...asset, storage_reference: asset.public_url };
      }

      const contentType = file.type || 'application/octet-stream';
      const presigned = await request('/files/presign', {
        method: 'POST',
        body: JSON.stringify({ filename: file.name, content_type: contentType, size_bytes: file.size, purpose, is_public: isPublic })
      });
      const uploaded = await fetch(presigned.upload_url, { method: 'PUT', headers: presigned.headers || { 'Content-Type': contentType }, body: file });
      if (!uploaded.ok) throw new Error(`Falha ao enviar arquivo ao armazenamento (${uploaded.status}). Verifique o CORS do R2/S3.`);

      const asset = await request('/files/complete', {
        method: 'POST',
        body: JSON.stringify({
          key: presigned.key, filename: file.name, content_type: contentType, size_bytes: file.size,
          checksum_sha256: null, purpose, is_public: isPublic
        })
      });
      return { ...asset, storage_reference: presigned.storage_reference };
    },
    myFiles: () => request('/files/me'),
    deleteFile: id => request(`/files/${encodeURIComponent(id)}`, { method: 'DELETE' }),
    registerDevice: payload => request('/devices', { method: 'POST', body: JSON.stringify(payload) }),
    devices: () => request('/devices'),
    removeDevice: id => request(`/devices/${encodeURIComponent(id)}`, { method: 'DELETE' }),
    saveConsent: payload => request('/privacy/consents', { method: 'POST', body: JSON.stringify(payload) }),
    consents: () => request('/privacy/consents'),
    createPrivacyRequest: payload => request('/privacy/requests', { method: 'POST', body: JSON.stringify(payload) }),
    privacyRequests: () => request('/privacy/requests'),
    createBroadcast: payload => request('/admin/broadcasts', { method: 'POST', body: JSON.stringify(payload) }),
    broadcasts: () => request('/admin/broadcasts'),
    sendBroadcast: id => request(`/admin/broadcasts/${encodeURIComponent(id)}/send`, { method: 'POST' }),
    cancelBroadcast: id => request(`/admin/broadcasts/${encodeURIComponent(id)}/cancel`, { method: 'POST' }),
    auditLogs: (limit = 100) => request(`/admin/audit?limit=${encodeURIComponent(limit)}`),

    createSupportTicket: payload => request('/support/tickets', { method: 'POST', body: JSON.stringify(payload) }),
    mySupportTickets: () => request('/support/tickets/me'),

    astrologyProfile: () => request('/astrology/me'),
    updateAstrologyProfile: payload => request('/astrology/me', { method: 'PUT', body: JSON.stringify(payload) }),
    compatibility: payload => request('/astrology/compatibility', { method: 'POST', body: JSON.stringify(payload) })
  };

  window.KeliAPI = api;
})();
