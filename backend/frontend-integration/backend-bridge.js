(() => {
  'use strict';

  const API = window.KeliAPI;
  if (!API) return;

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
  const escapeHtml = value => String(value ?? '').replace(/[&<>'"]/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[char]));
  const money = cents => Number(cents || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
  const dateTime = value => value ? new Date(value).toLocaleString('pt-BR') : '—';
  const statusMap = {
    pending_payment: 'Pendente', paid: 'Pago', in_progress: 'Em andamento', waiting_response: 'Aguardando resposta',
    completed: 'Concluído', cancelled: 'Cancelado', refunded: 'Reembolsado', approved: 'Aprovado', rejected: 'Recusado',
    scheduled: 'Agendado', confirmed: 'Confirmado', active: 'Ativo', expired: 'Expirado', live: 'Ao vivo', ended: 'Encerrada'
  };
  const translatedStatus = value => statusMap[value] || value || '—';
  const toast = text => {
    if (typeof window.kkToast === 'function') return window.kkToast(text);
    if (typeof window.toast === 'function') return window.toast(text);
    alert(text);
  };
  const setBusy = (button, busy, label = 'Aguarde...') => {
    if (!button) return;
    if (busy) {
      button.dataset.originalText = button.textContent;
      button.disabled = true;
      button.textContent = label;
    } else {
      button.disabled = false;
      button.textContent = button.dataset.originalText || button.textContent;
    }
  };

  function mapApiUser(user) {
    return {
      id: user.id,
      nome: user.name,
      email: user.email,
      telefone: user.phone || '',
      signo: user.sun_sign || '',
      vip: user.plan === 'vip' || user.role === 'admin',
      plan: user.plan === 'vip' ? 'VIP' : 'Gratuito',
      role: user.role === 'admin' ? 'admin' : 'user',
      status: user.is_blocked ? 'Bloqueado' : 'Ativo',
      birthdate: user.birth_date || '',
      birthtime: user.birth_time || '',
      city: user.birth_city || '',
      interest: user.main_interest || '',
      moedas: 0,
      nivel: user.role === 'admin' ? 'Administrador' : 'Buscador',
      dias: 1,
      apiBacked: true
    };
  }

  function syncLegacyUser(user) {
    const mapped = mapApiUser(user);
    try {
      (window.KKStorage || localStorage).setItem('keliKaliUser', JSON.stringify(mapped));
      (window.KKStorage || localStorage).setItem('keliKaliAuthenticated', '1');
    } catch {}
    document.body.classList.add('authenticated');
    $('#authScreen')?.setAttribute('style', 'display:none!important');
    try { window.updateUserUI?.(); window.refreshRoleUI?.(); } catch {}
    return mapped;
  }

  function clearLegacyUser() {
    try {
      (window.KKStorage || localStorage).removeItem('keliKaliUser');
      (window.KKStorage || localStorage).removeItem('keliKaliAuthenticated');
    } catch {}
    document.body.classList.remove('authenticated');
  }

  function currentApiUser() { return API.auth.user; }
  function isAdmin() { return currentApiUser()?.role === 'admin'; }
  function isVip() { return isAdmin() || currentApiUser()?.plan === 'vip'; }

  function ensurePage(id) {
    let page = document.getElementById(id);
    if (!page) {
      page = document.createElement('section');
      page.className = 'page';
      page.id = id;
      $('.app main')?.appendChild(page);
    }
    return page;
  }

  function loading(page, message = 'Carregando informações...') {
    page.innerHTML = `<div class="kk-v4-page"><div class="kk-backend-state"><div class="kk-backend-spinner"></div><h3>${escapeHtml(message)}</h3><p>Os dados estão sendo consultados no servidor.</p></div></div>`;
  }

  function errorState(page, error, retry) {
    const message = error?.message || 'Não foi possível carregar os dados.';
    page.innerHTML = `<div class="kk-v4-page"><div class="kk-v4-empty"><div class="icon">⚠️</div><h4>Não foi possível concluir</h4><p>${escapeHtml(message)}</p>${retry ? `<button class="btn gold" id="kkBackendRetry">Tentar novamente</button>` : ''}</div></div>`;
    if (retry) $('#kkBackendRetry')?.addEventListener('click', retry);
  }

  async function withError(page, callback) {
    try { return await callback(); }
    catch (error) { console.error(error); errorState(page, error, () => callback()); return null; }
  }

  function injectStyles() {
    if ($('#kkBackendStyles')) return;
    const style = document.createElement('style');
    style.id = 'kkBackendStyles';
    style.textContent = `
      .kk-backend-badge{position:fixed;right:18px;bottom:86px;z-index:9998;border:1px solid rgba(255,255,255,.14);background:rgba(20,11,35,.92);color:#f8e7ff;border-radius:999px;padding:9px 13px;font:700 12px/1.2 Inter,sans-serif;box-shadow:0 14px 40px rgba(0,0,0,.3);backdrop-filter:blur(12px)}
      .kk-backend-badge.ok{border-color:rgba(45,212,191,.45)}.kk-backend-badge.off{border-color:rgba(248,113,113,.45)}
      .kk-backend-state{min-height:340px;display:grid;place-content:center;text-align:center;padding:40px}.kk-backend-state p{color:var(--kk-v4-muted,#c9b9d8)}
      .kk-backend-spinner{width:44px;height:44px;margin:0 auto 18px;border:3px solid rgba(255,255,255,.14);border-top-color:#f8c35b;border-radius:50%;animation:kkBackendSpin .8s linear infinite}@keyframes kkBackendSpin{to{transform:rotate(360deg)}}
      .kk-api-form{display:grid;gap:13px}.kk-api-form label{display:grid;gap:7px;color:#eadcf7;font-weight:700}.kk-api-form input,.kk-api-form textarea,.kk-api-form select{width:100%;border:1px solid rgba(255,255,255,.13);background:rgba(13,7,25,.72);color:#fff;border-radius:14px;padding:13px 14px;outline:none}.kk-api-form textarea{min-height:110px;resize:vertical}
      .kk-api-actions{display:flex;gap:10px;flex-wrap:wrap}.kk-api-meta{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0}.kk-api-tag{padding:6px 9px;border-radius:999px;background:rgba(248,195,91,.12);border:1px solid rgba(248,195,91,.25);font-size:12px;font-weight:800}
      .kk-api-list{display:grid;gap:12px}.kk-api-row{display:flex;justify-content:space-between;gap:16px;align-items:center;padding:15px;border:1px solid rgba(255,255,255,.1);border-radius:16px;background:rgba(255,255,255,.035)}.kk-api-row small{display:block;color:var(--kk-v4-muted,#c9b9d8);margin-top:4px}
      .kk-api-chat{display:grid;grid-template-rows:minmax(340px,1fr) auto;min-height:560px;border:1px solid rgba(255,255,255,.11);border-radius:22px;overflow:hidden;background:rgba(11,6,22,.7)}.kk-api-chat-log{padding:20px;display:flex;flex-direction:column;gap:12px;overflow:auto}.kk-api-message{max-width:78%;padding:13px 15px;border-radius:17px;white-space:pre-wrap}.kk-api-message.user{align-self:flex-end;background:linear-gradient(135deg,#7c3aed,#db2777)}.kk-api-message.assistant{align-self:flex-start;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.1)}.kk-api-chat-form{display:grid;grid-template-columns:1fr auto;gap:10px;padding:14px;border-top:1px solid rgba(255,255,255,.1)}.kk-api-chat-form textarea{min-height:52px;max-height:150px}
      .kk-api-live-player{min-height:360px;border-radius:22px;background:radial-gradient(circle at 50% 30%,rgba(124,58,237,.25),transparent 45%),#08050e;display:grid;place-items:center;overflow:hidden;position:relative}.kk-api-live-player video{width:100%;height:100%;object-fit:cover}.kk-api-live-offline{text-align:center;color:#d8cce6}.kk-api-live-controls{display:flex;gap:10px;flex-wrap:wrap;margin-top:14px}
      @media(max-width:760px){.kk-backend-badge{bottom:76px;right:10px}.kk-api-row{align-items:flex-start;flex-direction:column}.kk-api-chat-form{grid-template-columns:1fr}.kk-api-message{max-width:92%}}
    `;
    document.head.appendChild(style);
  }

  function connectionBadge(text, ok) {
    let badge = $('#kkBackendBadge');
    if (!badge) {
      badge = document.createElement('div');
      badge.id = 'kkBackendBadge';
      document.body.appendChild(badge);
    }
    badge.className = `kk-backend-badge ${ok ? 'ok' : 'off'}`;
    badge.textContent = `${ok ? '●' : '○'} ${text}`;
  }

  async function checkConnection() {
    try {
      const info = await API.readiness();
      connectionBadge(`Servidor conectado • ${info.environment}`, true);
      return info;
    } catch {
      connectionBadge('Servidor desconectado', false);
      return null;
    }
  }

  let frontendConfigCache = null;
  async function frontendConfig() {
    if (!frontendConfigCache) frontendConfigCache = await API.frontendConfig();
    return frontendConfigCache;
  }

  function loadExternalScript(src, globalName) {
    if (globalName && window[globalName]) return Promise.resolve(window[globalName]);
    return new Promise((resolve, reject) => {
      const existing = document.querySelector(`script[src="${src}"]`);
      if (existing) {
        existing.addEventListener('load', () => resolve(globalName ? window[globalName] : true), { once: true });
        existing.addEventListener('error', reject, { once: true });
        return;
      }
      const script = document.createElement('script');
      script.src = src;
      script.async = true;
      script.defer = true;
      script.onload = () => resolve(globalName ? window[globalName] : true);
      script.onerror = () => reject(new Error('Não foi possível carregar o provedor de login.'));
      document.head.appendChild(script);
    });
  }

  async function finishSocialLogin(provider, idToken, name = null) {
    const tokens = await API.socialLogin(provider, idToken, name);
    syncLegacyUser(tokens.user);
    document.querySelector('#kkOfficialSocialModal')?.remove();
    toast(`Login com ${provider === 'google' ? 'Google' : 'Apple'} realizado.`);
    window.showPage?.(tokens.user.role === 'admin' ? 'adminAvancado' : 'home');
    await renderPage(tokens.user.role === 'admin' ? 'adminAvancado' : 'home');
  }

  function socialModal(title, body) {
    document.querySelector('#kkOfficialSocialModal')?.remove();
    const modal = document.createElement('div');
    modal.id = 'kkOfficialSocialModal';
    modal.className = 'kk-access-modal active';
    modal.innerHTML = `<div class="kk-access-card"><button class="kk-access-close" type="button" aria-label="Fechar">×</button><span class="eyebrow">AUTENTICAÇÃO SEGURA</span><h3>${escapeHtml(title)}</h3><div id="kkOfficialSocialBody">${body}</div></div>`;
    modal.querySelector('.kk-access-close').addEventListener('click', () => modal.remove());
    modal.addEventListener('click', event => { if (event.target === modal) modal.remove(); });
    document.body.appendChild(modal);
    return modal;
  }

  async function officialGoogleLogin() {
    const config = await frontendConfig();
    if (!config.google_enabled || !config.google_client_id) {
      toast('Login Google ainda não configurado. Informe GOOGLE_CLIENT_ID no backend.');
      return;
    }
    const modal = socialModal('Continuar com Google', '<p>Use sua conta Google para entrar ou criar sua conta.</p><div id="kkGoogleOfficialButton" style="display:flex;justify-content:center;margin-top:18px"></div><p class="kk-v4-legal-note" style="margin-top:16px">O aplicativo recebe somente o token de identidade validado pelo backend.</p>');
    try {
      await loadExternalScript('https://accounts.google.com/gsi/client', 'google');
      window.google.accounts.id.initialize({
        client_id: config.google_client_id,
        callback: async response => {
          try { await finishSocialLogin('google', response.credential); }
          catch (error) { toast(error.message); }
        }
      });
      window.google.accounts.id.renderButton(modal.querySelector('#kkGoogleOfficialButton'), {
        theme: 'outline', size: 'large', shape: 'pill', text: 'continue_with', width: 320, locale: 'pt-BR'
      });
    } catch (error) {
      modal.querySelector('#kkOfficialSocialBody').innerHTML = `<div class="kk-v4-legal-note">${escapeHtml(error.message)}</div>`;
    }
  }

  async function officialAppleLogin() {
    const config = await frontendConfig();
    if (!config.apple_enabled || !config.apple_client_id) {
      toast('Login Apple ainda não configurado. Informe APPLE_CLIENT_ID no backend.');
      return;
    }
    const modal = socialModal('Continuar com Apple', '<p>Uma janela segura da Apple será aberta para autenticação.</p><button class="btn gold" id="kkAppleOfficialButton" style="margin-top:16px;width:100%">Continuar com Apple</button>');
    modal.querySelector('#kkAppleOfficialButton').addEventListener('click', async event => {
      setBusy(event.currentTarget, true, 'Abrindo Apple...');
      try {
        await loadExternalScript('https://appleid.cdn-apple.com/appleauth/static/jsapi/appleid/1/en_US/appleid.auth.js');
        window.AppleID.auth.init({
          clientId: config.apple_client_id,
          scope: 'name email',
          redirectURI: config.apple_redirect_uri || location.origin + '/app/',
          usePopup: true
        });
        const result = await window.AppleID.auth.signIn();
        const token = result?.authorization?.id_token;
        if (!token) throw new Error('A Apple não retornou o token de identidade.');
        const name = result?.user?.name ? [result.user.name.firstName, result.user.name.lastName].filter(Boolean).join(' ') : null;
        await finishSocialLogin('apple', token, name);
      } catch (error) {
        toast(error?.error || error?.message || 'Não foi possível entrar com Apple.');
        setBusy(event.currentTarget, false);
      }
    });
  }

  function bindSocialLogin() {
    window.demoSocialLogin = provider => provider === 'Apple' ? officialAppleLogin() : officialGoogleLogin();
  }

  async function completeLogin(identifier, password, button) {
    setBusy(button, true, 'Entrando...');
    const msg = $('#loginMsg');
    if (msg) msg.textContent = '';
    try {
      const tokens = await API.login(identifier, password);
      syncLegacyUser(tokens.user);
      toast(`Bem-vinda, ${tokens.user.name}.`);
      window.showPage?.(tokens.user.role === 'admin' ? 'adminAvancado' : 'home');
      await renderPage(tokens.user.role === 'admin' ? 'adminAvancado' : 'home');
    } catch (error) {
      if (msg) msg.textContent = error.message;
      else toast(error.message);
    } finally { setBusy(button, false); }
  }

  function bindLogin() {
    const panel = $('#loginPanel');
    const old = panel?.querySelector('.main-login-btn');
    if (!old || old.dataset.apiBound === '1') return;
    const button = old.cloneNode(true);
    button.dataset.apiBound = '1';
    button.type = 'button';
    old.replaceWith(button);
    button.addEventListener('click', async event => {
      event.preventDefault();
      const identifier = $('#loginPhone')?.value.trim();
      const password = $('#loginPassword')?.value || '';
      const msg = $('#loginMsg');
      if (!identifier || !password) {
        if (msg) msg.textContent = 'Informe e-mail/telefone e senha.';
        return;
      }
      await completeLogin(identifier, password, button);
    }, true);
  }

  let registrationDraft = null;
  function bindRegistration() {
    window.startOnboarding = function () {
      const name = $('#regName')?.value.trim();
      const phone = $('#regPhone')?.value.trim();
      const email = $('#regEmail')?.value.trim();
      const password = $('#regPassword')?.value || '';
      const password2 = $('#regPassword2')?.value || '';
      const msg = $('#registerMsg');
      if (!name || !email || !password) { if (msg) msg.textContent = 'Preencha nome, e-mail e senha.'; return; }
      if (password.length < 8) { if (msg) msg.textContent = 'A senha deve ter pelo menos 8 caracteres.'; return; }
      if (password !== password2) { if (msg) msg.textContent = 'As senhas não conferem.'; return; }
      if (!$('#ageOk')?.checked || !$('#termsOk')?.checked) { if (msg) msg.textContent = 'Confirme idade e aceite os termos.'; return; }
      registrationDraft = { name, phone: phone || null, email, password };
      window.showAuthPanel?.('onboarding');
    };

    window.finishRegister = async function () {
      if (!registrationDraft) { window.showAuthPanel?.('register'); return; }
      const button = document.querySelector('#onboardingPanel button.btn.gold') || null;
      setBusy(button, true, 'Criando conta...');
      try {
        const tokens = await API.register({
          ...registrationDraft,
          main_interest: $('#dailyForecast')?.value === 'sim' ? 'previsoes-diarias' : 'espiritualidade',
          accepted_terms: true,
          is_over_18: true
        });
        API.auth.save(tokens);
        syncLegacyUser(tokens.user);
        registrationDraft = null;
        toast('Conta criada com sucesso.');
        window.showPage?.('home');
        await renderPage('home');
      } catch (error) { toast(error.message); }
      finally { setBusy(button, false); }
    };

    window.recoverPassword = async function () {
      const email = $('#recoverContact')?.value.trim();
      const msg = $('#recoverMsg');
      if (!email || !email.includes('@')) { if (msg) msg.textContent = 'Informe o e-mail cadastrado.'; return; }
      try {
        const response = await API.forgotPassword(email);
        if (msg) msg.textContent = response.development_reset_token
          ? `Modo local: token ${response.development_reset_token}`
          : response.message;
      } catch (error) { if (msg) msg.textContent = error.message; }
    };
  }

  function bindAdminLogin() {
    window.kkAdminAccessLogin = async function () {
      const email = $('#kkAdminEmail')?.value.trim();
      const password = $('#kkAdminPassword')?.value || '';
      const msg = $('#kkAdminAccessMessage');
      try {
        const tokens = await API.login(email, password);
        if (tokens.user.role !== 'admin') throw new Error('Esta conta não possui permissão administrativa.');
        syncLegacyUser(tokens.user);
        window.kkCloseAdminAccess?.();
        window.showPage?.('adminAvancado');
        await renderPage('adminAvancado');
      } catch (error) { if (msg) msg.textContent = error.message; }
    };
  }

  window.logoutUser = async function () {
    await API.logout().catch(() => null);
    clearLegacyUser();
    $('#authScreen')?.removeAttribute('style');
    window.showAuthPanel?.('login');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  async function renderHome() {
    const page = ensurePage('home');
    if (!currentApiUser() || isAdmin()) return;
    const existing = page.innerHTML;
    try {
      const [daily, live, notifications, wallet] = await Promise.all([
        API.dailyToday(), API.activeLive().catch(() => null), API.notifications().catch(() => []), API.wallet().catch(() => null)
      ]);
      const u = currentApiUser();
      const block = `
        <section class="kk-v4-hero" id="kkApiHomeHero">
          <div class="kk-v4-hero-row"><div><span class="eyebrow">DADOS SINCRONIZADOS</span><h2>Olá, ${escapeHtml(u.name)} ✨</h2><p>Sua conta, jornada diária, carteira e notificações estão conectadas ao backend.</p></div><div class="kk-api-meta"><span class="kk-api-tag">${u.plan === 'vip' ? '👑 VIP' : '🌙 Gratuito'}</span><span class="kk-api-tag">🪙 ${wallet?.balance ?? 0} moedas</span><span class="kk-api-tag">🔔 ${notifications.filter(n => !n.is_read).length} novas</span></div></div>
          <div class="kk-api-actions"><button class="btn gold" onclick="showPage('dailyJourney')">Continuar jornada</button>${live ? `<button class="btn secondary" onclick="showPage('live')">🔴 Entrar na live</button>` : ''}</div>
        </section>`;
      const old = $('#kkApiHomeHero', page);
      if (old) old.outerHTML = block;
      else page.insertAdjacentHTML('afterbegin', block);
      if (daily.energy_used && daily.question_used && u.plan !== 'vip') {
        page.insertAdjacentHTML('afterbegin', `<div class="kk-live-note">Você concluiu os dois benefícios gratuitos de hoje. O VIP está disponível para continuar a experiência.</div>`);
      }
      if (!existing.trim()) page.innerHTML += '<div class="kk-v4-empty"><div class="icon">✨</div><h4>Seu painel está pronto</h4></div>';
    } catch (error) { console.warn('Home backend:', error); }
  }

  async function renderDaily() {
    const page = ensurePage('dailyJourney');
    loading(page, 'Preparando sua jornada de hoje...');
    await withError(page, async () => {
      const state = await API.dailyToday();
      page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">JORNADA DIÁRIA</span><h2>Energia + Pergunta do Dia</h2><p>Cada benefício é liberado uma vez por dia e registrado na sua conta, mesmo quando você troca de dispositivo.</p></section>
        <div class="kk-v4-grid two">
          <article class="kk-v4-card"><span class="kk-v4-chip ${state.energy_used ? 'gold' : ''}">${state.energy_used ? '✓ Concluída' : '1º passo'}</span><h4>Energia Diária</h4>${state.energy_result ? `<div class="kk-api-meta"><span class="kk-api-tag">${escapeHtml(state.energy_result.title || state.energy_result.name || 'Energia revelada')}</span></div><p>${escapeHtml(state.energy_result.message || state.energy_result.interpretation || JSON.stringify(state.energy_result))}</p>` : '<p>Revele a energia central que pode orientar seu dia.</p>'}${state.energy_used ? '' : '<button class="btn gold" id="kkApiRevealEnergy">Revelar energia</button>'}</article>
          <article class="kk-v4-card"><span class="kk-v4-chip ${state.question_used ? 'gold' : ''}">${state.question_used ? '✓ Concluída' : '2º passo'}</span><h4>1 Pergunta Gratuita</h4>${state.question_answer ? `<p><strong>${escapeHtml(state.question)}</strong></p><div class="kk-v4-legal-note">${escapeHtml(state.question_answer)}</div>` : `<div class="kk-api-form"><label>Sua pergunta<textarea id="kkApiDailyQuestion" placeholder="Escreva uma pergunta clara e objetiva"></textarea></label><button class="btn gold" id="kkApiAskDaily" ${!state.energy_used ? 'disabled' : ''}>Enviar pergunta</button></div>`}</article>
        </div>${state.energy_used && state.question_used && !isVip() ? `<section class="kk-v4-card"><h4>Você concluiu a experiência gratuita de hoje ✨</h4><p>Uma nova energia e pergunta serão liberadas no próximo dia. O VIP libera Tarot, jogos, IA Keli, Live e conteúdos premium.</p><button class="btn gold" onclick="showPage('vip')">Conhecer o VIP</button></section>` : ''}</div>`;
      $('#kkApiRevealEnergy')?.addEventListener('click', async event => {
        setBusy(event.currentTarget, true, 'Revelando...');
        try { await API.revealEnergy(); await renderDaily(); } catch (error) { toast(error.message); setBusy(event.currentTarget, false); }
      });
      $('#kkApiAskDaily')?.addEventListener('click', async event => {
        const question = $('#kkApiDailyQuestion')?.value.trim();
        if (!question || question.length < 5) return toast('Escreva uma pergunta mais completa.');
        setBusy(event.currentTarget, true, 'Consultando...');
        try { await API.askDaily(question); await renderDaily(); } catch (error) { toast(error.message); setBusy(event.currentTarget, false); }
      });
    });
  }

  let serviceCache = [];
  async function renderServices() {
    const page = ensurePage('consultas');
    loading(page, 'Carregando consultas...');
    await withError(page, async () => {
      serviceCache = await API.services();
      page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">CONSULTAS</span><h2>Escolha sua experiência.</h2><p>Os preços e serviços são carregados do banco de dados e podem ser administrados sem alterar o código.</p></section><div class="kk-v4-grid three">${serviceCache.map(service => `<article class="kk-v4-card"><span class="kk-v4-chip ${service.is_urgent ? 'gold' : ''}">${service.is_urgent ? '⚡ Urgente' : service.is_video ? '🎥 Vídeo' : escapeHtml(service.category)}</span><h4>${escapeHtml(service.name)}</h4><p>${escapeHtml(service.description)}</p><div class="kk-v4-price">${money(service.price_cents)}</div><div class="kk-api-meta"><span class="kk-api-tag">⏱ ${service.estimated_minutes} min</span></div><button class="btn gold kkApiBuyService" data-id="${service.id}">Comprar</button></article>`).join('')}</div></div>`;
      $$('.kkApiBuyService', page).forEach(button => button.addEventListener('click', () => openServiceCheckout(button.dataset.id)));
    });
  }

  async function openServiceCheckout(serviceId) {
    const service = serviceCache.find(item => item.id === serviceId) || await API.service(serviceId);
    const question = prompt(`Escreva sua pergunta para “${service.name}” (pode deixar em branco):`) || null;
    try {
      const order = await API.createOrder({ service_id: service.id, question });
      const payment = await API.checkout({ order_id: order.id, method: 'pix' });
      showPaymentModal(payment, service.name);
    } catch (error) { toast(error.message); }
  }

  function showPaymentModal(payment, title) {
    let modal = $('#kkApiPaymentModal');
    if (!modal) {
      modal = document.createElement('div');
      modal.id = 'kkApiPaymentModal';
      modal.className = 'kk-access-modal';
      document.body.appendChild(modal);
    }
    modal.innerHTML = `<div class="kk-access-card"><button class="kk-access-close" onclick="document.getElementById('kkApiPaymentModal').classList.remove('active')">×</button><span class="eyebrow">CHECKOUT</span><h3>${escapeHtml(title)}</h3><p>Pagamento criado no backend.</p><div class="kk-v4-price">${money(payment.amount_cents)}</div>${payment.pix_qr_code ? `<div class="kk-v4-legal-note" style="word-break:break-all">PIX: ${escapeHtml(payment.pix_qr_code)}</div>` : ''}<div class="kk-api-actions">${payment.provider === 'dev' ? `<button class="btn gold" id="kkApiApprovePayment">Aprovar pagamento local</button>` : payment.checkout_url ? `<a class="btn gold" href="${escapeHtml(payment.checkout_url)}" target="_blank" rel="noopener">Abrir pagamento</a>` : ''}</div></div>`;
    modal.classList.add('active');
    $('#kkApiApprovePayment')?.addEventListener('click', async event => {
      setBusy(event.currentTarget, true, 'Aprovando...');
      try {
        await API.approveDevPayment(payment.id);
        modal.classList.remove('active');
        const me = await API.me(); API.auth.saveUser(me); syncLegacyUser(me);
        toast('Pagamento aprovado no ambiente local.');
        renderPage('minhasCompras');
      } catch (error) { toast(error.message); setBusy(event.currentTarget, false); }
    });
  }

  async function renderOrders() {
    const page = ensurePage('minhasCompras');
    loading(page, 'Carregando suas compras...');
    await withError(page, async () => {
      const orders = await API.myOrders();
      page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">MINHA CONTA</span><h2>Minhas compras.</h2><p>Pedidos e respostas são consultados diretamente no backend.</p></section>${orders.length ? `<div class="kk-api-list">${orders.map(order => `<div class="kk-api-row"><div><strong>Pedido ${escapeHtml(order.id.slice(0,8))}</strong><small>${dateTime(order.created_at)}${order.deadline_at ? ` • Prazo: ${dateTime(order.deadline_at)}` : ''}</small>${order.response_text ? `<p>${escapeHtml(order.response_text)}</p>` : ''}${order.response_video_url ? `<video controls playsinline style="max-width:420px;width:100%;margin-top:10px" src="${escapeHtml(order.response_video_url)}"></video>` : ''}</div><div><span class="kk-api-tag">${translatedStatus(order.status)}</span><strong style="display:block;margin-top:8px">${money(order.amount_cents)}</strong></div></div>`).join('')}</div>` : `<div class="kk-v4-empty"><div class="icon">🛒</div><h4>Nenhuma compra</h4><p>Seus pedidos aparecerão aqui.</p><button class="btn gold" onclick="showPage('consultas')">Ver consultas</button></div>`}</div>`;
    });
  }

  async function renderVip() {
    const page = ensurePage('vip');
    loading(page, 'Consultando sua assinatura...');
    await withError(page, async () => {
      const subscriptions = await API.subscriptions();
      const active = subscriptions.find(item => item.status === 'active');
      page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">KELI KALI VIP</span><h2>${active ? 'Seu VIP está ativo ✨' : 'Desbloqueie a experiência completa.'}</h2><p>Tarot contextual, IA Keli, Jogos, Live, Comunidade, Astrologia e conteúdos premium.</p></section><div class="kk-v4-plan-compare"><article class="kk-v4-plan"><span class="kk-v4-chip">Gratuito</span><div class="kk-v4-price">R$ 0</div><ul><li>1 Energia Diária</li><li>1 Pergunta por dia</li><li>Consultas avulsas</li></ul></article><article class="kk-v4-plan vip"><span class="kk-v4-chip gold">VIP</span><div class="kk-v4-price">R$ 49,90 <small>/mês</small></div><ul><li>Tarot completo</li><li>IA Keli</li><li>Jogos e moedas</li><li>Live e comunidade</li><li>Conteúdos VIP</li></ul>${active ? `<div class="kk-api-meta"><span class="kk-api-tag">Ativo até ${dateTime(active.expires_at)}</span></div><button class="btn secondary" id="kkApiCancelVip">Cancelar renovação</button>` : `<button class="btn gold" id="kkApiSubscribeVip">Assinar VIP</button>`}</article></div></div>`;
      $('#kkApiSubscribeVip')?.addEventListener('click', async event => {
        setBusy(event.currentTarget, true, 'Criando checkout...');
        try { const payment = await API.checkout({ subscription: true, method: 'pix' }); showPaymentModal(payment, 'Assinatura VIP'); }
        catch (error) { toast(error.message); setBusy(event.currentTarget, false); }
      });
      $('#kkApiCancelVip')?.addEventListener('click', async event => {
        if (!confirm('Cancelar a renovação da assinatura?')) return;
        setBusy(event.currentTarget, true, 'Cancelando...');
        try { await API.cancelSubscription(); toast('Assinatura cancelada.'); await renderVip(); }
        catch (error) { toast(error.message); setBusy(event.currentTarget, false); }
      });
    });
  }

  async function renderTarot() {
    const page = ensurePage('tarot');
    if (!isVip()) {
      page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">TAROT • VIP</span><h2>Leituras personalizadas e salvas.</h2><p>Assine o VIP para gerar cartas relacionadas à pergunta e manter o histórico na sua conta.</p><button class="btn gold" onclick="showPage('vip')">Conhecer VIP</button></section></div>`;
      return;
    }
    page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">TAROT CONTEXTUAL</span><h2>Faça sua pergunta.</h2><p>O backend identifica o tema, seleciona as cartas e salva a interpretação.</p></section><div class="kk-v4-grid two"><article class="kk-v4-card"><div class="kk-api-form"><label>Pergunta<textarea id="kkApiTarotQuestion" placeholder="Ex.: Quais energias cercam meu relacionamento?"></textarea></label><label>Tiragem<select id="kkApiTarotSpread"><option value="one_card">1 carta</option><option value="three_cards" selected>3 cartas</option><option value="love">Amor</option><option value="work">Trabalho</option><option value="spiritual">Espiritual</option></select></label><label>Baralho<select id="kkApiTarotDeck"><option value="tarot">Tarot</option><option value="cigano">Baralho Cigano</option></select></label><button class="btn gold" id="kkApiTarotSubmit">Realizar tiragem</button></div></article><article class="kk-v4-card" id="kkApiTarotResult"><h4>Sua leitura aparecerá aqui</h4><p>As cartas serão selecionadas de acordo com o tema da pergunta.</p></article></div></div>`;
    $('#kkApiTarotSubmit')?.addEventListener('click', async event => {
      const question = $('#kkApiTarotQuestion')?.value.trim();
      if (!question || question.length < 5) return toast('Escreva uma pergunta mais completa.');
      setBusy(event.currentTarget, true, 'Tirando as cartas...');
      try {
        const reading = await API.tarotReading({ question, spread: $('#kkApiTarotSpread').value, deck: $('#kkApiTarotDeck').value });
        $('#kkApiTarotResult').innerHTML = `<span class="kk-v4-chip gold">${escapeHtml(reading.theme)}</span><h4>${escapeHtml(reading.question)}</h4><div class="kk-v4-grid">${reading.cards.map(card => `<div class="kk-v4-card"><div style="font-size:36px">${escapeHtml(card.emoji || card.symbol || '🃏')}</div><strong>${escapeHtml(card.name)}</strong><small style="display:block;color:var(--kk-v4-muted)">${escapeHtml(card.position || '')}</small><p>${escapeHtml(card.meaning || card.message || '')}</p></div>`).join('')}</div><div class="kk-v4-legal-note" style="white-space:pre-wrap">${escapeHtml(reading.interpretation)}</div>`;
      } catch (error) { toast(error.message); }
      finally { setBusy(event.currentTarget, false); }
    });
  }

  async function renderReadings() {
    const page = ensurePage('minhasLeituras');
    loading(page, 'Carregando suas leituras...');
    await withError(page, async () => {
      const daily = await API.dailyToday();
      let readings = [];
      if (isVip()) readings = await API.tarotReadings();
      page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">HISTÓRICO</span><h2>Minhas leituras.</h2><p>Dados preservados na sua conta.</p></section>${daily.question_answer ? `<article class="kk-v4-card"><span class="kk-v4-chip">Pergunta diária</span><h4>${escapeHtml(daily.question)}</h4><p>${escapeHtml(daily.question_answer)}</p></article>` : ''}${readings.length ? `<div class="kk-v4-grid two">${readings.map(reading => `<article class="kk-v4-card"><span class="kk-v4-chip gold">${escapeHtml(reading.deck)}</span><h4>${escapeHtml(reading.question)}</h4><p>${escapeHtml(reading.interpretation.slice(0,260))}${reading.interpretation.length > 260 ? '…' : ''}</p><div class="kk-api-meta">${reading.cards.map(card => `<span class="kk-api-tag">${escapeHtml(card.name)}</span>`).join('')}</div></article>`).join('')}</div>` : `<div class="kk-v4-empty"><div class="icon">📖</div><h4>Nenhuma leitura salva</h4></div>`}</div>`;
    });
  }

  let aiConversationId = null;
  async function renderAI() {
    const page = ensurePage('assistente');
    if (!isVip()) {
      page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">IA KELI • VIP</span><h2>Converse com sua assistente espiritual.</h2><p>O acesso à IA Keli está disponível no plano VIP.</p><button class="btn gold" onclick="showPage('vip')">Desbloquear</button></section></div>`;
      return;
    }
    loading(page, 'Abrindo a IA Keli...');
    await withError(page, async () => {
      const conversations = await API.conversations();
      if (!aiConversationId) aiConversationId = conversations[0]?.id || (await API.createConversation('Conversa com a IA Keli')).id;
      const messages = await API.messages(aiConversationId);
      page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">IA KELI</span><h2>Conversa salva na sua conta.</h2><p>As mensagens são processadas pelo provedor configurado no backend.</p></section><div class="kk-api-chat"><div class="kk-api-chat-log" id="kkApiAiLog">${messages.length ? messages.map(message => `<div class="kk-api-message ${message.role === 'user' ? 'user' : 'assistant'}">${escapeHtml(message.content)}</div>`).join('') : '<div class="kk-api-message assistant">Olá ✨ Como posso ajudar na sua reflexão hoje?</div>'}</div><div class="kk-api-chat-form"><textarea id="kkApiAiInput" placeholder="Escreva sua mensagem..."></textarea><button class="btn gold" id="kkApiAiSend">Enviar</button></div></div></div>`;
      const log = $('#kkApiAiLog'); if (log) log.scrollTop = log.scrollHeight;
      $('#kkApiAiSend')?.addEventListener('click', async event => {
        const input = $('#kkApiAiInput'); const message = input?.value.trim();
        if (!message) return;
        setBusy(event.currentTarget, true, 'Enviando...');
        try { await API.sendMessage(aiConversationId, message); await renderAI(); }
        catch (error) { toast(error.message); setBusy(event.currentTarget, false); }
      });
    });
  }

  async function renderNotifications() {
    const page = ensurePage('notificacoes');
    loading(page, 'Carregando notificações...');
    await withError(page, async () => {
      const notifications = await API.notifications();
      page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><div class="kk-v4-hero-row"><div><span class="eyebrow">CENTRAL DE NOTIFICAÇÕES</span><h2>Seus avisos.</h2></div><button class="btn secondary" id="kkApiReadAll">Marcar todas como lidas</button></div></section><div class="kk-api-list">${notifications.length ? notifications.map(item => `<div class="kk-api-row ${item.is_read ? '' : 'unread'}"><div><strong>${escapeHtml(item.title)}</strong><p>${escapeHtml(item.message)}</p><small>${dateTime(item.created_at)}</small></div>${item.is_read ? '<span class="kk-api-tag">Lida</span>' : `<button class="small-btn kkApiReadNtf" data-id="${item.id}">Marcar como lida</button>`}</div>`).join('') : '<div class="kk-v4-empty"><div class="icon">🔔</div><h4>Nenhuma notificação</h4></div>'}</div></div>`;
      $('#kkApiReadAll')?.addEventListener('click', async () => { await API.readAllNotifications(); await renderNotifications(); });
      $$('.kkApiReadNtf').forEach(button => button.addEventListener('click', async () => { await API.readNotification(button.dataset.id); await renderNotifications(); }));
    });
  }

  async function renderProfile() {
    const page = ensurePage('perfilCliente');
    loading(page, 'Carregando seu perfil...');
    await withError(page, async () => {
      const user = await API.me();
      page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">MINHA CONTA</span><h2>Perfil e configurações.</h2><p>Alterações salvas no backend.</p></section><div class="kk-v4-grid two"><article class="kk-v4-card"><h4>Dados pessoais</h4><div class="kk-api-form"><label>Nome<input id="kkApiProfileName" value="${escapeHtml(user.name)}"></label><label>Telefone<input id="kkApiProfilePhone" value="${escapeHtml(user.phone || '')}"></label><label>Data de nascimento<input id="kkApiProfileBirth" type="date" value="${escapeHtml(user.birth_date || '')}"></label><label>Cidade<input id="kkApiProfileCity" value="${escapeHtml(user.birth_city || '')}"></label><label>Interesse principal<input id="kkApiProfileInterest" value="${escapeHtml(user.main_interest || '')}"></label><button class="btn gold" id="kkApiSaveProfile">Salvar</button></div></article><article class="kk-v4-card"><h4>Conta</h4><div class="kk-api-meta"><span class="kk-api-tag">${escapeHtml(user.email)}</span><span class="kk-api-tag">${user.plan === 'vip' ? 'VIP' : 'Gratuito'}</span><span class="kk-api-tag">${user.role === 'admin' ? 'Administrador' : 'Cliente'}</span></div><p>Cadastro: ${dateTime(user.created_at)}</p><button class="btn secondary" onclick="logoutUser()">Sair da conta</button></article></div></div>`;
      $('#kkApiSaveProfile')?.addEventListener('click', async event => {
        setBusy(event.currentTarget, true, 'Salvando...');
        try {
          const updated = await API.updateProfile({ name: $('#kkApiProfileName').value.trim(), phone: $('#kkApiProfilePhone').value.trim() || null, birth_date: $('#kkApiProfileBirth').value || null, birth_city: $('#kkApiProfileCity').value.trim() || null, main_interest: $('#kkApiProfileInterest').value.trim() || null });
          API.auth.saveUser(updated); syncLegacyUser(updated); toast('Perfil atualizado.');
        } catch (error) { toast(error.message); }
        finally { setBusy(event.currentTarget, false); }
      });
    });
  }

  async function renderContents(adminMode = false) {
    const page = ensurePage(adminMode ? 'conteudosAdmin' : 'conteudos');
    loading(page, adminMode ? 'Abrindo publicação...' : 'Carregando conteúdos...');
    await withError(page, async () => {
      if (adminMode && !isAdmin()) throw new Error('Acesso exclusivo do administrador.');
      const contents = await API.contents();
      if (!adminMode) {
        page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">BIBLIOTECA</span><h2>Conteúdos publicados.</h2><p>Materiais do backend disponíveis de acordo com seu plano ou compra.</p></section><div class="kk-v4-grid three">${contents.length ? contents.map(item => `<article class="kk-v4-card"><span class="kk-v4-chip ${item.access_level === 'vip' ? 'gold' : ''}">${escapeHtml(item.access_level)}</span><h4>${escapeHtml(item.title)}</h4><p>${escapeHtml(item.description)}</p>${item.has_access ? `<a class="btn gold" href="${escapeHtml(item.file_url)}" target="_blank" rel="noopener">Abrir conteúdo</a>` : `<button class="btn secondary" onclick="showPage('${item.access_level === 'vip' ? 'vip' : 'consultas'}')">${item.access_level === 'vip' ? 'Assinar VIP' : `Comprar ${money(item.price_cents)}`}</button>`}</article>`).join('') : '<div class="kk-v4-empty"><div class="icon">📚</div><h4>Nenhum conteúdo publicado</h4></div>'}</div></div>`;
        return;
      }
      page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">ADMIN • CONTEÚDOS</span><h2>Publicar arquivo.</h2><p>Ao publicar, o conteúdo passa a aparecer para os usuários autorizados em qualquer dispositivo.</p></section><div class="kk-v4-grid two"><article class="kk-v4-card"><div class="kk-api-form"><label>Título<input id="kkApiContentTitle"></label><label>Descrição<textarea id="kkApiContentDescription"></textarea></label><label>Categoria<input id="kkApiContentCategory" value="Conteúdo"></label><label>Acesso<select id="kkApiContentAccess"><option value="free">Gratuito</option><option value="vip">VIP</option><option value="paid">Pago</option></select></label><label>Preço em reais<input id="kkApiContentPrice" type="number" min="0" step="0.01" value="0"></label><label>Arquivo<input id="kkApiContentFile" type="file" accept="image/*,video/*,audio/*,.pdf"></label><button class="btn gold" id="kkApiPublishContent">Publicar</button></div></article><article class="kk-v4-card"><h4>Publicações</h4><div class="kk-api-list">${contents.map(item => `<div class="kk-api-row"><div><strong>${escapeHtml(item.title)}</strong><small>${escapeHtml(item.category)} • ${escapeHtml(item.status)}</small></div><span class="kk-api-tag">${escapeHtml(item.access_level)}</span></div>`).join('') || '<p>Nenhum conteúdo.</p>'}</div></article></div></div>`;
      $('#kkApiPublishContent')?.addEventListener('click', async event => {
        const file = $('#kkApiContentFile').files[0];
        if (!file) return toast('Selecione um arquivo.');
        const title = $('#kkApiContentTitle').value.trim();
        const description = $('#kkApiContentDescription').value.trim();
        if (title.length < 2 || description.length < 5) return toast('Informe título e descrição.');
        const form = new FormData();
        form.append('title', title); form.append('description', description); form.append('category', $('#kkApiContentCategory').value.trim() || 'Conteúdo');
        form.append('access_level', $('#kkApiContentAccess').value); form.append('price_cents', String(Math.round(Number($('#kkApiContentPrice').value || 0) * 100)));
        form.append('is_featured', 'false'); form.append('file', file);
        setBusy(event.currentTarget, true, 'Publicando...');
        try { await API.adminPublishContentWithFile(form); toast('Conteúdo publicado.'); await renderContents(true); }
        catch (error) { toast(error.message); setBusy(event.currentTarget, false); }
      });
    });
  }

  async function renderCommunity() {
    const page = ensurePage('comunidade');
    if (!isVip()) { page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">COMUNIDADE • VIP</span><h2>Compartilhe sua jornada.</h2><button class="btn gold" onclick="showPage('vip')">Desbloquear comunidade</button></section></div>`; return; }
    loading(page, 'Carregando comunidade...');
    await withError(page, async () => {
      const posts = await API.feed();
      page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">COMUNIDADE</span><h2>Feed espiritual.</h2></section><article class="kk-v4-card"><div class="kk-api-form"><label>Nova publicação<textarea id="kkApiPostText" placeholder="Compartilhe uma reflexão..."></textarea></label><button class="btn gold" id="kkApiCreatePost">Publicar</button></div></article><div class="kk-api-list" style="margin-top:16px">${posts.map(post => `<article class="kk-v4-card"><p>${escapeHtml(post.text)}</p><small>${dateTime(post.created_at)}</small><div class="kk-api-actions"><button class="small-btn kkApiLikePost" data-id="${post.id}">❤️ ${post.likes_count}</button><button class="small-btn kkApiCommentPost" data-id="${post.id}">💬 ${post.comments_count}</button></div></article>`).join('') || '<div class="kk-v4-empty"><div class="icon">👥</div><h4>O feed está vazio</h4></div>'}</div></div>`;
      $('#kkApiCreatePost')?.addEventListener('click', async event => { const text = $('#kkApiPostText').value.trim(); if (!text) return; setBusy(event.currentTarget, true, 'Publicando...'); try { await API.createPost({ text, media_url: null }); await renderCommunity(); } catch (error) { toast(error.message); setBusy(event.currentTarget, false); } });
      $$('.kkApiLikePost').forEach(button => button.addEventListener('click', async () => { await API.likePost(button.dataset.id); await renderCommunity(); }));
      $$('.kkApiCommentPost').forEach(button => button.addEventListener('click', async () => { const text = prompt('Seu comentário:'); if (text) { await API.comment(button.dataset.id, text); await renderCommunity(); } }));
    });
  }

  async function renderGames() {
    const page = ensurePage('jogos');
    if (!isVip()) { page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">JOGOS • VIP</span><h2>Jogos místicos e recompensas.</h2><button class="btn gold" onclick="showPage('vip')">Desbloquear jogos</button></section></div>`; return; }
    loading(page, 'Carregando progresso...');
    await withError(page, async () => {
      const [progress, wallet] = await Promise.all([API.gameProgress(), API.wallet()]);
      const games = [['daily-card','🃏','Carta do Dia'],['quiz','🧠','Quiz Místico'],['wheel','🎡','Roda da Sorte'],['intuition','👁️','Portal da Intuição']];
      page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">JOGOS</span><h2>Nível ${progress.level} • ${progress.xp} XP</h2><p>Sequência: ${progress.streak} dias • Carteira: ${wallet.balance} moedas.</p></section><div class="kk-v4-grid four">${games.map(([key, icon, name]) => `<article class="kk-v4-card"><div style="font-size:46px">${icon}</div><h4>${name}</h4><button class="btn gold kkApiPlayGame" data-key="${key}">Jogar</button></article>`).join('')}</div><article class="kk-v4-card" id="kkApiGameResult"><h4>Escolha um jogo</h4></article></div>`;
      $$('.kkApiPlayGame').forEach(button => button.addEventListener('click', async event => {
        setBusy(event.currentTarget, true, 'Jogando...');
        try { const play = await API.playGame({ game_key: button.dataset.key, answer: null }); $('#kkApiGameResult').innerHTML = `<span class="kk-v4-chip gold">+${play.xp_earned} XP • +${play.coins_earned} moedas</span><h4>Resultado</h4><pre style="white-space:pre-wrap;color:#fff">${escapeHtml(JSON.stringify(play.result, null, 2))}</pre>`; }
        catch (error) { toast(error.message); }
        finally { setBusy(event.currentTarget, false); }
      }));
    });
  }

  async function renderAgenda() {
    const page = ensurePage('agenda');
    loading(page, 'Carregando agenda...');
    await withError(page, async () => {
      const [services, appointments] = await Promise.all([API.services(), API.myAppointments()]);
      page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">AGENDA</span><h2>Agende sua consulta.</h2><p>O servidor bloqueia conflitos de horário.</p></section><div class="kk-v4-grid two"><article class="kk-v4-card"><div class="kk-api-form"><label>Serviço<select id="kkApiAppointmentService">${services.map(service => `<option value="${service.id}">${escapeHtml(service.name)} — ${money(service.price_cents)}</option>`).join('')}</select></label><label>Data<input id="kkApiAppointmentDate" type="date" min="${new Date().toISOString().slice(0,10)}"></label><label>Horário<input id="kkApiAppointmentTime" type="time" value="10:00"></label><label>Observação<textarea id="kkApiAppointmentNotes"></textarea></label><button class="btn gold" id="kkApiCreateAppointment">Agendar</button></div></article><article class="kk-v4-card"><h4>Meus agendamentos</h4><div class="kk-api-list">${appointments.map(item => `<div class="kk-api-row"><div><strong>${escapeHtml(item.appointment_date)} às ${escapeHtml(item.start_time.slice(0,5))}</strong><small>${translatedStatus(item.status)}</small></div>${item.status !== 'cancelled' && item.status !== 'completed' ? `<button class="small-btn danger kkApiCancelAppointment" data-id="${item.id}">Cancelar</button>` : ''}</div>`).join('') || '<p>Nenhum agendamento.</p>'}</div></article></div></div>`;
      $('#kkApiCreateAppointment')?.addEventListener('click', async event => {
        const date = $('#kkApiAppointmentDate').value; const time = $('#kkApiAppointmentTime').value;
        if (!date || !time) return toast('Selecione data e horário.');
        setBusy(event.currentTarget, true, 'Agendando...');
        try { await API.createAppointment({ service_id: $('#kkApiAppointmentService').value, appointment_date: date, start_time: time, notes: $('#kkApiAppointmentNotes').value.trim() || null }); toast('Consulta agendada.'); await renderAgenda(); }
        catch (error) { toast(error.message); setBusy(event.currentTarget, false); }
      });
      $$('.kkApiCancelAppointment').forEach(button => button.addEventListener('click', async () => { if (confirm('Cancelar este agendamento?')) { await API.cancelAppointment(button.dataset.id); await renderAgenda(); } }));
    });
  }


  async function renderAstrology() {
    const page = ensurePage('astrologia');
    loading(page, 'Carregando seu mapa astral...');
    let profile = null;
    try { profile = await API.astrologyProfile(); }
    catch (error) { if (error.status !== 404) return errorState(page, error, renderAstrology); }
    const signs = ['Áries','Touro','Gêmeos','Câncer','Leão','Virgem','Libra','Escorpião','Sagitário','Capricórnio','Aquário','Peixes'];
    page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">ASTROLOGIA</span><h2>Seu perfil astrológico.</h2><p>Dados salvos no servidor e disponíveis em todos os seus dispositivos.</p></section><div class="kk-v4-grid two"><article class="kk-v4-card"><h4>Dados de nascimento</h4><div class="kk-api-form"><label>Data<input id="kkApiAstroDate" type="date" value="${escapeHtml(profile?.birth_date || currentApiUser()?.birth_date || '')}"></label><label>Horário<input id="kkApiAstroTime" type="time" value="${escapeHtml((profile?.birth_time || '').slice(0,5))}"></label><label>Cidade<input id="kkApiAstroCity" value="${escapeHtml(profile?.birth_city || currentApiUser()?.birth_city || '')}"></label><button class="btn gold" id="kkApiSaveAstro">Salvar mapa</button></div></article><article class="kk-v4-card"><h4>Resumo</h4>${profile ? `<div class="kk-api-meta"><span class="kk-api-tag">☀️ ${escapeHtml(profile.sun_sign)}</span>${profile.moon_sign ? `<span class="kk-api-tag">🌙 ${escapeHtml(profile.moon_sign)}</span>` : ''}${profile.ascendant ? `<span class="kk-api-tag">↗ ${escapeHtml(profile.ascendant)}</span>` : ''}</div><p>Atualizado em ${dateTime(profile.updated_at)}.</p>` : '<p>Preencha seus dados para gerar o signo solar e manter o mapa cadastrado.</p>'}</article></div><article class="kk-v4-card" style="margin-top:16px"><h4>Compatibilidade amorosa ${isVip() ? '' : '• VIP'}</h4><div class="kk-api-form"><label>Primeiro signo<select id="kkApiSignOne">${signs.map(sign=>`<option>${sign}</option>`).join('')}</select></label><label>Segundo signo<select id="kkApiSignTwo">${signs.map(sign=>`<option>${sign}</option>`).join('')}</select></label><button class="btn secondary" id="kkApiCompatibility">Analisar compatibilidade</button><div id="kkApiCompatibilityResult"></div></div></article></div>`;
    $('#kkApiSaveAstro')?.addEventListener('click', async event => {
      const birthDate = $('#kkApiAstroDate').value, birthCity = $('#kkApiAstroCity').value.trim();
      if (!birthDate || birthCity.length < 2) return toast('Informe data e cidade de nascimento.');
      setBusy(event.currentTarget, true, 'Salvando...');
      try { profile = await API.updateAstrologyProfile({ birth_date: birthDate, birth_time: $('#kkApiAstroTime').value || null, birth_city: birthCity, latitude: null, longitude: null, moon_sign: null, ascendant: null, chart_data: {} }); toast('Mapa astral salvo.'); await renderAstrology(); }
      catch (error) { toast(error.message); setBusy(event.currentTarget, false); }
    });
    $('#kkApiCompatibility')?.addEventListener('click', async event => {
      if (!isVip()) { window.showPage?.('vip'); return; }
      setBusy(event.currentTarget, true, 'Analisando...');
      try { const result = await API.compatibility({ first_sign: $('#kkApiSignOne').value, second_sign: $('#kkApiSignTwo').value }); $('#kkApiCompatibilityResult').innerHTML = `<div class="kk-v4-legal-note"><strong>${result.score}% de compatibilidade</strong><br>${escapeHtml(result.summary)}<br><small>${escapeHtml(result.note)}</small></div>`; }
      catch (error) { toast(error.message); }
      finally { setBusy(event.currentTarget, false); }
    });
  }

  async function renderWallet() {
    const page = ensurePage('carteira');
    loading(page, 'Consultando sua carteira...');
    await withError(page, async () => {
      const wallet = await API.wallet();
      page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">CARTEIRA MÍSTICA</span><h2>${wallet.balance} moedas disponíveis.</h2><p>Suas moedas ficam vinculadas à conta e podem ser usadas nos recursos e presentes da plataforma.</p></section><div class="kk-v4-grid three"><article class="kk-v4-card"><div style="font-size:42px">🌹</div><h4>Rosa</h4><p>10 moedas</p></article><article class="kk-v4-card"><div style="font-size:42px">🔮</div><h4>Cristal</h4><p>25 moedas</p></article><article class="kk-v4-card"><div style="font-size:42px">👑</div><h4>Coroa</h4><p>100 moedas</p></article></div><div class="kk-v4-legal-note" style="margin-top:16px">As transações são registradas no backend. Presentes ficam disponíveis durante uma live ativa.</div></div>`;
    });
  }

  async function renderSupport() {
    const page = ensurePage('suporte');
    loading(page, 'Carregando seus chamados...');
    await withError(page, async () => {
      const tickets = await API.mySupportTickets();
      page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">SUPORTE</span><h2>Como podemos ajudar?</h2><p>Abra um chamado e acompanhe a resposta pelo aplicativo.</p></section><div class="kk-v4-grid two"><article class="kk-v4-card"><div class="kk-api-form"><label>Assunto<input id="kkApiTicketSubject" maxlength="180"></label><label>Mensagem<textarea id="kkApiTicketMessage" maxlength="5000"></textarea></label><button class="btn gold" id="kkApiCreateTicket">Enviar chamado</button></div></article><article class="kk-v4-card"><h4>Meus chamados</h4><div class="kk-api-list">${tickets.map(ticket=>`<div class="kk-api-row"><div><strong>${escapeHtml(ticket.subject)}</strong><small>${translatedStatus(ticket.status)} • ${dateTime(ticket.created_at)}</small>${ticket.admin_response ? `<p>${escapeHtml(ticket.admin_response)}</p>` : ''}</div></div>`).join('') || '<p>Nenhum chamado aberto.</p>'}</div></article></div></div>`;
      $('#kkApiCreateTicket')?.addEventListener('click', async event => {
        const subject=$('#kkApiTicketSubject').value.trim(), message=$('#kkApiTicketMessage').value.trim();
        if(subject.length<3 || message.length<5) return toast('Preencha assunto e mensagem.');
        setBusy(event.currentTarget,true,'Enviando...');
        try { await API.createSupportTicket({subject,message}); toast('Chamado enviado.'); await renderSupport(); }
        catch(error){ toast(error.message); setBusy(event.currentTarget,false); }
      });
    });
  }

  async function renderHistory() {
    const page = ensurePage('historico');
    loading(page, 'Carregando seu histórico...');
    await withError(page, async () => {
      const [orders, readings, payments, appointments] = await Promise.all([API.myOrders(), API.tarotReadings(), API.myPayments(), API.myAppointments()]);
      const rows = [
        ...orders.map(item=>({date:item.created_at,title:'Pedido',detail:`${translatedStatus(item.status)} • ${money(item.amount_cents)}`})),
        ...readings.map(item=>({date:item.created_at,title:'Tiragem de Tarot',detail:item.question})),
        ...payments.map(item=>({date:item.created_at,title:'Pagamento',detail:`${translatedStatus(item.status)} • ${money(item.amount_cents)}`})),
        ...appointments.map(item=>({date:item.created_at,title:'Agendamento',detail:`${item.appointment_date} às ${String(item.start_time).slice(0,5)} • ${translatedStatus(item.status)}`}))
      ].sort((a,b)=>new Date(b.date)-new Date(a.date));
      page.innerHTML=`<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">HISTÓRICO</span><h2>Sua jornada em um só lugar.</h2><p>Pedidos, pagamentos, leituras e agendamentos registrados no servidor.</p></section><div class="kk-api-list">${rows.map(row=>`<div class="kk-api-row"><div><strong>${escapeHtml(row.title)}</strong><small>${dateTime(row.date)}</small><p>${escapeHtml(row.detail)}</p></div></div>`).join('') || '<div class="kk-v4-empty"><div class="icon">🕰️</div><h4>Nenhum registro ainda</h4></div>'}</div></div>`;
    });
  }

  async function renderPremiumContents() {
    const page = ensurePage('cursosPremium');
    loading(page, 'Carregando conteúdos premium...');
    await withError(page, async () => {
      const contents = (await API.contents()).filter(item => item.access_level !== 'free');
      page.innerHTML=`<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">CONTEÚDOS PREMIUM</span><h2>Biblioteca exclusiva.</h2><p>Vídeos, áudios, PDFs e experiências publicados pela administração.</p></section><div class="kk-v4-grid three">${contents.map(item=>`<article class="kk-v4-card"><span class="kk-v4-chip ${item.access_level==='vip'?'gold':''}">${escapeHtml(item.access_level)}</span><h4>${escapeHtml(item.title)}</h4><p>${escapeHtml(item.description)}</p>${item.has_access?`<a class="btn gold" href="${escapeHtml(item.file_url)}" target="_blank" rel="noopener">Abrir</a>`:`<button class="btn secondary" onclick="showPage('${item.access_level==='vip'?'vip':'conteudos'}')">${item.access_level==='vip'?'Assinar VIP':`Comprar ${money(item.price_cents)}`}</button>`}</article>`).join('') || '<div class="kk-v4-empty"><div class="icon">✨</div><h4>Nenhum conteúdo premium publicado</h4></div>'}</div></div>`;
    });
  }

  let liveRoom = null;
  async function renderLive(adminMode = false) {
    const page = ensurePage(adminMode ? 'liveAdmin' : 'live');
    loading(page, 'Consultando a transmissão...');
    await withError(page, async () => {
      const active = await API.activeLive();
      if (!adminMode) {
        if (!active) { page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">LIVE</span><h2>Nenhuma transmissão ao vivo.</h2><p>Você receberá uma notificação quando a Keli entrar ao vivo.</p></section><div class="kk-api-live-player"><div class="kk-api-live-offline"><div style="font-size:64px">🌙</div><h3>Offline</h3></div></div></div>`; return; }
        if (active.vip_only && !isVip()) { page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">LIVE VIP</span><h2>${escapeHtml(active.title)}</h2><p>Esta transmissão é exclusiva para assinantes.</p><button class="btn gold" onclick="showPage('vip')">Assinar VIP</button></section></div>`; return; }
        page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">🔴 AO VIVO</span><h2>${escapeHtml(active.title)}</h2><p>${escapeHtml(active.description)}</p></section><div class="kk-api-live-player" id="kkApiLivePlayer"><div class="kk-api-live-offline"><div style="font-size:64px">🎥</div><h3>Pronta para entrar</h3><p>A câmera da cliente permanece bloqueada.</p></div></div><div class="kk-api-live-controls"><button class="btn gold" id="kkApiJoinLive">Entrar na transmissão</button><button class="btn secondary" id="kkApiRequestSpeak">Pedir fala</button><button class="small-btn" id="kkApiLikeLive">❤️ Curtir</button></div></div>`;
        $('#kkApiJoinLive')?.addEventListener('click', async event => { setBusy(event.currentTarget, true, 'Conectando...'); try { const join = await API.joinLive(active.id); await connectLiveKit(join, false); } catch (error) { toast(error.message); setBusy(event.currentTarget, false); } });
        $('#kkApiRequestSpeak')?.addEventListener('click', async () => { try { await API.requestSpeak(active.id); toast('Pedido de fala enviado.'); } catch (error) { toast(error.message); } });
        $('#kkApiLikeLive')?.addEventListener('click', async () => { await API.likeLive(active.id); toast('Você curtiu a live.'); });
        return;
      }
      if (!isAdmin()) throw new Error('Acesso exclusivo do administrador.');
      page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><span class="eyebrow">ESTÚDIO LIVE</span><h2>Transmissão dentro da plataforma.</h2><p>LiveKit/WebRTC transmite câmera e áudio sem TikTok, Instagram ou Meet.</p></section>${active ? `<div class="kk-api-live-player" id="kkApiLivePlayer"><div class="kk-api-live-offline"><div style="font-size:64px">🔴</div><h3>${escapeHtml(active.title)}</h3><p>${translatedStatus(active.status)}</p></div></div><div class="kk-api-live-controls"><button class="btn gold" id="kkApiStartExistingLive">Abrir câmera / transmitir</button><button class="btn secondary" id="kkApiEndLive">Encerrar live</button></div>` : `<article class="kk-v4-card"><div class="kk-api-form"><label>Título<input id="kkApiLiveTitle" value="Leitura Espiritual ao Vivo"></label><label>Descrição<textarea id="kkApiLiveDescription">Entre, acompanhe a leitura e envie sua pergunta no chat.</textarea></label><label><input type="checkbox" id="kkApiLiveVip" style="width:auto"> Exclusiva VIP</label><button class="btn gold" id="kkApiCreateLive">Criar e iniciar live</button></div></article>`}</div>`;
      $('#kkApiCreateLive')?.addEventListener('click', async event => { setBusy(event.currentTarget, true, 'Criando sala...'); try { const created = await API.createLive({ title: $('#kkApiLiveTitle').value.trim(), description: $('#kkApiLiveDescription').value.trim(), vip_only: $('#kkApiLiveVip').checked, scheduled_at: null }); const join = await API.startLive(created.id); await renderLive(true); setTimeout(() => connectLiveKit(join, true), 100); } catch (error) { toast(error.message); setBusy(event.currentTarget, false); } });
      $('#kkApiStartExistingLive')?.addEventListener('click', async event => { setBusy(event.currentTarget, true, 'Abrindo câmera...'); try { const join = await API.startLive(active.id); await connectLiveKit(join, true); } catch (error) { toast(error.message); setBusy(event.currentTarget, false); } });
      $('#kkApiEndLive')?.addEventListener('click', async () => { if (!confirm('Encerrar a transmissão?')) return; await API.endLive(active.id); if (liveRoom) { liveRoom.disconnect(); liveRoom = null; } await renderLive(true); });
    });
  }

  async function connectLiveKit(join, adminMode) {
    const player = $('#kkApiLivePlayer');
    if (!player) return;
    if (!window.LivekitClient) {
      player.innerHTML = `<div class="kk-api-live-offline"><div style="font-size:54px">⚙️</div><h3>SDK LiveKit não carregado</h3><p>O backend gerou a sala e as permissões. Rode pelo pacote Docker para carregar a transmissão completa.</p><small>${escapeHtml(join.server_url)}</small></div>`;
      return;
    }
    if (liveRoom) liveRoom.disconnect();
    const room = new window.LivekitClient.Room({ adaptiveStream: true, dynacast: true });
    liveRoom = room;
    room.on(window.LivekitClient.RoomEvent.TrackSubscribed, track => {
      const element = track.attach();
      player.innerHTML = '';
      player.appendChild(element);
    });
    await room.connect(join.server_url, join.token);
    if (adminMode) {
      await room.localParticipant.setCameraEnabled(true);
      await room.localParticipant.setMicrophoneEnabled(true);
      const publications = [...room.localParticipant.videoTrackPublications.values()];
      const videoTrack = publications[0]?.track;
      if (videoTrack) { player.innerHTML = ''; player.appendChild(videoTrack.attach()); }
    }
    toast('Conectado à sala da plataforma.');
  }

  async function renderAdmin() {
    const page = ensurePage('adminAvancado');
    if (!isAdmin()) { page.innerHTML = '<div class="kk-v4-page"><div class="kk-v4-empty"><h4>Acesso restrito</h4></div></div>'; return; }
    loading(page, 'Carregando painel administrativo...');
    await withError(page, async () => {
      const [dashboard, orders, users] = await Promise.all([API.adminDashboard(), API.adminOrders(), API.adminUsers()]);
      page.innerHTML = `<div class="kk-v4-page"><section class="kk-v4-hero"><div class="kk-v4-hero-row"><div><span class="eyebrow">ADMINISTRADOR</span><h2>Central operacional.</h2><p>Indicadores, usuários, pedidos, conteúdos e Live consultados no backend.</p></div><div class="kk-api-actions"><button class="btn gold" onclick="showPage('liveAdmin')">Estúdio Live</button><button class="btn secondary" onclick="showPage('conteudosAdmin')">Publicar conteúdo</button></div></div></section><div class="kk-v4-grid"><div class="kk-v4-stat"><span>Usuários</span><strong>${dashboard.users_total}</strong><small>${dashboard.vip_users} VIP</small></div><div class="kk-v4-stat"><span>Pedidos</span><strong>${dashboard.orders_total}</strong><small>${dashboard.pending_orders} pendentes</small></div><div class="kk-v4-stat"><span>Urgentes</span><strong>${dashboard.urgent_orders}</strong><small>fila prioritária</small></div><div class="kk-v4-stat"><span>Receita</span><strong>${money(dashboard.revenue_cents)}</strong><small>pagamentos aprovados</small></div></div><div class="kk-v4-grid two"><article class="kk-v4-card"><h4>Pedidos recentes</h4><div class="kk-api-list">${orders.slice(0,20).map(order => `<div class="kk-api-row"><div><strong>${escapeHtml(order.id.slice(0,8))}</strong><small>${translatedStatus(order.status)} • ${money(order.amount_cents)}</small></div><select class="kkApiOrderStatus" data-id="${order.id}"><option value="paid">Pago</option><option value="in_progress">Em andamento</option><option value="waiting_response">Aguardando resposta</option><option value="completed">Concluído</option><option value="cancelled">Cancelado</option></select></div>`).join('') || '<p>Nenhum pedido.</p>'}</div></article><article class="kk-v4-card"><h4>Usuários</h4><div class="kk-api-list">${users.slice(0,20).map(user => `<div class="kk-api-row"><div><strong>${escapeHtml(user.name)}</strong><small>${escapeHtml(user.email)} • ${user.plan}</small></div><span class="kk-api-tag">${user.is_blocked ? 'Bloqueado' : user.role}</span></div>`).join('')}</div></article></div></div>`;
      $$('.kkApiOrderStatus').forEach(select => { select.value = orders.find(order => order.id === select.dataset.id)?.status || 'paid'; select.addEventListener('change', async () => { try { await API.adminOrderStatus(select.dataset.id, select.value); toast('Status atualizado.'); } catch (error) { toast(error.message); } }); });
    });
  }

  const backendPages = new Set(['home','dailyJourney','consultas','minhasCompras','minhasLeituras','vip','tarot','assistente','notificacoes','perfilCliente','conteudos','conteudosAdmin','comunidade','jogos','agenda','live','liveAdmin','adminAvancado','astrologia','carteira','suporte','historico','cursosPremium']);

  async function renderPage(id) {
    if (!currentApiUser()) return;
    switch (id) {
      case 'home': return renderHome();
      case 'dailyJourney': return renderDaily();
      case 'consultas': return renderServices();
      case 'minhasCompras': return renderOrders();
      case 'minhasLeituras': return renderReadings();
      case 'vip': return renderVip();
      case 'tarot': return renderTarot();
      case 'assistente': return renderAI();
      case 'notificacoes': return renderNotifications();
      case 'perfilCliente': return renderProfile();
      case 'conteudos': return renderContents(false);
      case 'conteudosAdmin': return renderContents(true);
      case 'comunidade': return renderCommunity();
      case 'jogos': return renderGames();
      case 'agenda': return renderAgenda();
      case 'astrologia': return renderAstrology();
      case 'carteira': return renderWallet();
      case 'suporte': return renderSupport();
      case 'historico': return renderHistory();
      case 'cursosPremium': return renderPremiumContents();
      case 'live': return renderLive(false);
      case 'liveAdmin': return renderLive(true);
      case 'adminAvancado': return renderAdmin();
      default: return undefined;
    }
  }

  function hookNavigation() {
    const original = window.showPage;
    if (typeof original !== 'function' || original.__apiHooked) return;
    const wrapped = function (id) {
      const result = original.apply(this, arguments);
      if (backendPages.has(id)) setTimeout(() => renderPage(id), 10);
      return result;
    };
    wrapped.__apiHooked = true;
    window.showPage = wrapped;
  }

  async function restoreSession() {
    if (!API.auth.accessToken) {
      if (localStorage.getItem('keliKaliUser')) clearLegacyUser();
      return false;
    }
    try {
      const user = await API.me();
      API.auth.saveUser(user);
      syncLegacyUser(user);
      return true;
    } catch {
      API.auth.clear();
      clearLegacyUser();
      return false;
    }
  }

  async function boot() {
    injectStyles();
    bindRegistration();
    bindAdminLogin();
    hookNavigation();
    await checkConnection();
    const restored = await restoreSession();
    bindLogin();
    setTimeout(bindLogin, 900);
    setTimeout(bindAdminLogin, 900);
    if (restored) {
      const target = isAdmin() ? 'adminAvancado' : 'home';
      window.showPage?.(target);
      await renderPage(target);
    }
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => setTimeout(boot, 40));
  else setTimeout(boot, 40);

  window.KeliBackendBridge = { renderPage, checkConnection, restoreSession };
})();
