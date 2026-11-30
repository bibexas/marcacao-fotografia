document.documentElement.classList.add('js');

function updateThemeButtonLabel() {
  const buttons = document.querySelectorAll('[data-theme-toggle]');
  if (!buttons.length) return;
  const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
  buttons.forEach((button) => {
    button.textContent = isDark ? 'modo claro' : 'modo escuro';
    button.setAttribute('aria-pressed', String(isDark));
  });
}

function toggleTheme() {
  const root = document.documentElement;
  const next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
  root.setAttribute('data-theme', next);
  localStorage.setItem('bv-theme', next);
  updateThemeButtonLabel();
}

const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

document.querySelectorAll('[data-theme-toggle]').forEach((button) => {
  button.addEventListener('click', toggleTheme);
});
updateThemeButtonLabel();

const bookingForm = document.querySelector('[data-availability-url]');
if (bookingForm) {
  const dateInput = bookingForm.querySelector('[name="data_sessao"]');
  const startContainer = bookingForm.querySelector('[data-time-start]');
  const endContainer = bookingForm.querySelector('[data-time-end]');
  const availabilityStatus = bookingForm.querySelector('#horarios-indisponiveis');
  let occupiedTimes = [];
  let availabilityRequest = null;
  let selectedStart = '';

  const today = new Date();
  dateInput.min = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`;

  const toMinutes = (value) => {
    const [hour, minute] = value.split(':').map(Number);
    return hour * 60 + minute;
  };
  const toTime = (minutes) =>
    `${String(Math.floor(minutes / 60)).padStart(2, '0')}:${String(minutes % 60).padStart(2, '0')}`;

  function showTimePlaceholder(container, text) {
    const placeholder = document.createElement('p');
    placeholder.className = 'time-choice-placeholder';
    placeholder.textContent = text;
    container.replaceChildren(placeholder);
  }

  function addTimeChoice(container, name, value, unavailable) {
    const wrapper = document.createElement('div');
    wrapper.className = `time-chip ${unavailable ? 'is-occupied' : 'is-available'}`;
    const radio = document.createElement('input');
    radio.type = 'radio';
    radio.name = name;
    radio.value = value;
    radio.id = `${name}-${value.replace(':', '-')}`;
    radio.required = true;
    radio.disabled = unavailable;
    radio.setAttribute('aria-label', `${value}, ${unavailable ? 'ocupado' : 'disponível'}`);
    const label = document.createElement('label');
    label.htmlFor = radio.id;
    label.textContent = value;
    wrapper.append(radio, label);
    container.append(wrapper);
  }

  function isUnavailable(start, end) {
    return occupiedTimes.some((slot) =>
      start < toMinutes(slot.fim) && end > toMinutes(slot.inicio)
    );
  }

  function renderEndTimes() {
    endContainer.replaceChildren();
    if (!selectedStart) {
      showTimePlaceholder(endContainer, 'Selecione primeiro uma hora de início.');
      return;
    }

    const start = toMinutes(selectedStart);
    for (let end = start + 30; end <= 22 * 60; end += 30) {
      const value = toTime(end);
      addTimeChoice(endContainer, 'hora_fim', value, isUnavailable(start, end));
    }
  }

  function renderStartTimes() {
    startContainer.replaceChildren();
    selectedStart = '';
    renderEndTimes();
    let hasAvailableStart = false;
    for (let start = 8 * 60; start < 22 * 60; start += 30) {
      const value = toTime(start);
      const unavailable = isUnavailable(start, start + 30);
      if (!unavailable) hasAvailableStart = true;
      addTimeChoice(startContainer, 'hora_inicio', value, unavailable);
    }
    return hasAvailableStart;
  }

  async function loadUnavailableTimes() {
    availabilityRequest?.abort();
    occupiedTimes = [];
    selectedStart = '';
    showTimePlaceholder(startContainer, 'A carregar horários…');
    showTimePlaceholder(endContainer, 'Escolha primeiro uma hora de início.');

    if (!dateInput.value) {
      availabilityStatus.textContent = '';
      showTimePlaceholder(startContainer, 'Selecione primeiro uma data.');
      showTimePlaceholder(endContainer, 'Selecione primeiro uma data.');
      return;
    }

    availabilityRequest = new AbortController();
    const currentRequest = availabilityRequest;
    availabilityStatus.textContent = 'A carregar horários…';

    try {
      const url = new URL(bookingForm.dataset.availabilityUrl, window.location.href);
      url.searchParams.set('data', dateInput.value);
      const response = await fetch(url, { signal: currentRequest.signal });
      if (!response.ok) throw new Error('Não foi possível carregar os horários.');

      const data = await response.json();
      if (!Array.isArray(data.horarios) || data.horarios.some(
        (slot) => typeof slot.inicio !== 'string'
          || typeof slot.fim !== 'string'
          || !/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(slot.inicio)
          || !/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(slot.fim)
          || slot.inicio >= slot.fim
      )) {
        throw new Error('Resposta de horários inválida.');
      }

      if (currentRequest.signal.aborted) return;
      occupiedTimes = data.horarios;
      const hasAvailableStart = renderStartTimes();
      availabilityStatus.textContent = !hasAvailableStart
        ? 'Não há horários livres para iniciar neste dia. Escolha outra data.'
        : occupiedTimes.length
          ? 'Os horários ocupados aparecem a vermelho e não podem ser selecionados.'
          : 'Todos os horários estão livres para seleção.';
    } catch (error) {
      if (error.name !== 'AbortError' && !currentRequest.signal.aborted) {
        showTimePlaceholder(startContainer, 'Não foi possível carregar os horários.');
        showTimePlaceholder(endContainer, 'Selecione outra data para tentar novamente.');
        availabilityStatus.textContent = 'Não foi possível carregar os horários.';
      }
    }
  }

  dateInput.addEventListener('change', loadUnavailableTimes);
  startContainer.addEventListener('change', (event) => {
    const selected = event.target;
    if (!(selected instanceof HTMLInputElement) || selected.name !== 'hora_inicio') return;
    selectedStart = selected.value;
    renderEndTimes();
  });
}

document.querySelectorAll('[data-year]').forEach((element) => {
  element.textContent = new Date().getFullYear();
});

const header = document.querySelector('[data-header]');
if (header) {
  const sentinel = document.createElement('div');
  sentinel.setAttribute('aria-hidden', 'true');
  sentinel.style.height = '1px';
  document.body.prepend(sentinel);
  const observer = new IntersectionObserver(([entry]) => {
    header.classList.toggle('is-solid', !entry.isIntersecting);
  });
  observer.observe(sentinel);
}

const menuToggle = document.querySelector('.menu-toggle');
const mobileMenu = document.querySelector('.mobile-menu');
let previousFocus = null;

function closeMenu() {
  if (!menuToggle || !mobileMenu) return;
  menuToggle.setAttribute('aria-expanded', 'false');
  menuToggle.setAttribute('aria-label', 'Abrir menu');
  mobileMenu.setAttribute('aria-hidden', 'true');
  mobileMenu.setAttribute('inert', '');
  mobileMenu.classList.remove('is-open');
  document.body.classList.remove('menu-open');
  previousFocus?.focus();
}

function toggleMenu() {
  if (!menuToggle || !mobileMenu) return;
  const open = menuToggle.getAttribute('aria-expanded') !== 'true';
  if (!open) {
    closeMenu();
    return;
  }
  previousFocus = document.activeElement;
  menuToggle.setAttribute('aria-expanded', 'true');
  menuToggle.setAttribute('aria-label', 'Fechar menu');
  mobileMenu.removeAttribute('inert');
  mobileMenu.setAttribute('aria-hidden', 'false');
  mobileMenu.classList.add('is-open');
  document.body.classList.add('menu-open');
  mobileMenu.querySelector('a')?.focus();
}

if (menuToggle && mobileMenu) {
  menuToggle.addEventListener('click', toggleMenu);
  mobileMenu.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') closeMenu();
    if (event.key === 'Tab') {
      const items = [...mobileMenu.querySelectorAll('a, button')];
      if (!items.length) return;
      const first = items[0];
      const last = items[items.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }
  });
  mobileMenu.querySelectorAll('a').forEach((link) => link.addEventListener('click', closeMenu));
}

function filterFrames(category, button) {
  const filters = button?.closest('[data-portfolio-filters]');
  if (!filters) return;
  const buttons = [...filters.querySelectorAll('button')];
  const items = [...document.querySelectorAll('[data-portfolio-item]')];

  buttons.forEach((filterButton) => {
    const selected = filterButton === button;
    filterButton.classList.toggle('is-active', selected);
    filterButton.setAttribute('aria-pressed', String(selected));
  });

  items.forEach((item) => {
    item.hidden = category !== 'todos' && item.dataset.category !== category;
  });
}

document.querySelectorAll('[data-portfolio-filters]').forEach((filters) => {
  filters.addEventListener('click', (event) => {
    const button = event.target.closest('button[data-filter]');
    if (!button || !filters.contains(button)) return;
    filterFrames(button.dataset.filter, button);
  });
});

const revealObserver = reducedMotion ? null : new IntersectionObserver((entries, observer) => {
  entries.forEach((entry) => {
    if (entry.isIntersecting) {
      entry.target.classList.add('is-visible');
      observer.unobserve(entry.target);
    }
  });
}, { threshold:0.01, rootMargin:'0px 0px -40px 0px' });
document.querySelectorAll('[data-reveal]').forEach((element, index) => {
  element.style.setProperty('--i', index);
  if (revealObserver) revealObserver.observe(element);
  else element.classList.add('is-visible');
});


// Botão "Marcar sessão" fixo no telemóvel: só aparece depois de passar o topo
// da página, para nunca tapar os botões principais do início.
const ctaMovel = document.querySelector('.cta-movel');
if (ctaMovel) {
  const topo = document.querySelector('.hero, .cabecalho-pagina, main > .secao');
  if (topo && 'IntersectionObserver' in window) {
    new IntersectionObserver(([entry]) => {
      ctaMovel.classList.toggle('is-visivel', !entry.isIntersecting);
    }).observe(topo);
  } else {
    ctaMovel.classList.add('is-visivel');
  }
}
