document.documentElement.classList.add('js');

const savedTheme = localStorage.getItem('bv-theme');
if (savedTheme === 'light' || savedTheme === 'dark') {
  document.documentElement.setAttribute('data-theme', savedTheme);
}

function updateThemeButtonLabel() {
  const buttons = document.querySelectorAll('[data-theme-toggle], #themeBtn');
  if (!buttons.length) return;
  const current = document.documentElement.getAttribute('data-theme');
  const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
  const isDark = current ? current === 'dark' : prefersDark;
  buttons.forEach((button) => {
    button.textContent = isDark ? 'modo claro' : 'modo escuro';
    button.setAttribute('aria-pressed', String(isDark));
  });
}

function toggleTheme() {
  const root = document.documentElement;
  const current = root.getAttribute('data-theme');
  const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
  const next = current
    ? current === 'dark' ? 'light' : 'dark'
    : prefersDark ? 'light' : 'dark';
  root.setAttribute('data-theme', next);
  localStorage.setItem('bv-theme', next);
  updateThemeButtonLabel();
}

function toggleFaq(element) {
  if (element instanceof HTMLDetailsElement) {
    element.open = !element.open;
    return;
  }
  element.classList.toggle('open');
}

const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

document.querySelectorAll('[data-theme-toggle], #themeBtn').forEach((button) => {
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
document.querySelectorAll('[data-today]').forEach((element) => {
  element.textContent = new Intl.DateTimeFormat('pt-PT',{dateStyle:'full'}).format(new Date());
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
  const filters = button?.closest('[data-portfolio-filters], .filters');
  if (!filters) return;
  const buttons = [...filters.querySelectorAll('button')];
  const items = [...document.querySelectorAll('[data-portfolio-item], .frame')];

  buttons.forEach((filterButton) => {
    const selected = filterButton === button;
    filterButton.classList.toggle('is-active', selected);
    filterButton.classList.toggle('active', selected);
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
}, { threshold:0.12 });
document.querySelectorAll('[data-reveal]').forEach((element, index) => {
  element.style.setProperty('--i', index);
  if (revealObserver) revealObserver.observe(element);
  else element.classList.add('is-visible');
});

document.querySelectorAll('[data-copy-code]').forEach((button) => {
  button.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(button.dataset.copyCode);
      const original = button.textContent;
      button.textContent = 'Código copiado';
      window.setTimeout(() => { button.textContent = original; }, 1600);
    } catch {
      button.textContent = 'Não foi possível copiar';
    }
  });
});

const stepper = document.querySelector('[data-stepper]');
if (stepper) {
  const current = stepper.dataset.current;
  const states = [...stepper.querySelectorAll('[data-state]')].map((item) => item.dataset.state);
  const index = states.indexOf(current);
  states.forEach((_, itemIndex) => {
    const item = stepper.querySelectorAll('[data-state]')[itemIndex];
    if (itemIndex < index) item.classList.add('is-complete');
    if (itemIndex === index) item.classList.add('is-current');
  });
  if (!reducedMotion) {
    const line = stepper.querySelector('.is-current');
    line?.animate([{ transform:'scale(1)' }, { transform:'scale(1.08)' }, { transform:'scale(1)' }], { duration:700 });
  }
}

document.querySelectorAll('[data-submission-form]').forEach((form) => {
  const grid = form.querySelector('.calendar-grid');
  const weekdays = form.querySelector('.calendar-weekdays');
  const title = form.querySelector('#calendario-titulo');
  let dateInput = form.querySelector('[name="data_sessao"]');
  const startContainer = form.querySelector('.time-start');
  const endContainer = form.querySelector('.time-end');
  const status = form.querySelector('#horarios-indisponiveis');
  const summary = form.querySelector('[data-booking-summary]');
  const calendarioUrl = form.dataset.calendarioUrl;
  const horariosUrl = form.dataset.horariosUrl;
  const now = new Date();
  let viewYear = now.getFullYear();
  let viewMonth = now.getMonth();
  let selectedDate = '';
  let occupied = [];
  let start = '';
  let end = '';

  const ptFormatter = new Intl.DateTimeFormat('pt-PT', { weekday:'narrow' });
  const monthFormatter = new Intl.DateTimeFormat('pt-PT', { month:'long', year:'numeric' });
  const dateFormatter = new Intl.DateTimeFormat('pt-PT', { weekday:'long', day:'numeric', month:'long' });
  const mondayLabels = ['Seg','Ter','Qua','Qui','Sex','Sáb','Dom'];
  weekdays.innerHTML = mondayLabels.map((label) => `<span>${label}</span>`).join('');

  const toIso = (date) => `${date.getFullYear()}-${String(date.getMonth()+1).padStart(2,'0')}-${String(date.getDate()).padStart(2,'0')}`;
  const minutes = (value) => {
    const [hour, minute] = value.split(':').map(Number);
    return hour * 60 + minute;
  };
  const timeString = (value) => `${String(Math.floor(value/60)).padStart(2,'0')}:${String(value%60).padStart(2,'0')}`;

  function createRadio(container, name, value, disabled = false) {
    const wrapper = document.createElement('div');
    wrapper.className = 'time-chip';
    const radio = document.createElement('input');
    radio.type = 'radio';
    radio.name = name;
    radio.value = value;
    radio.id = `${name}-${value}`;
    radio.required = true;
    radio.disabled = disabled;
    const label = document.createElement('label');
    label.htmlFor = radio.id;
    label.textContent = value;
    wrapper.append(radio, label);
    container.append(wrapper);
  }

  function crossesOccupied(startValue, endValue) {
    const startMinutes = minutes(startValue);
    const endMinutes = minutes(endValue);
    return occupied.some(({inicio, fim}) => startMinutes < minutes(fim) && endMinutes > minutes(inicio));
  }

  function updateSummary() {
    if (!selectedDate || !start || !end) {
      summary.textContent = selectedDate ? 'Escolha uma hora de início e uma hora de fim.' : 'Escolha uma data e hora.';
      return;
    }
    const date = new Date(`${selectedDate}T12:00:00`);
    const duration = (minutes(end) - minutes(start)) / 60;
    summary.textContent = `${dateFormatter.format(date)} · ${start}–${end} (${duration} h)`;
  }

  function renderTimes() {
    startContainer.replaceChildren();
    endContainer.replaceChildren();
    start = '';
    end = '';
    for (let value = 8*60; value < 22*60; value += 30) {
      const text = timeString(value);
      const disabled = occupied.some(({inicio, fim}) => value >= minutes(inicio) && value < minutes(fim));
      createRadio(startContainer, 'hora_inicio', text, disabled);
    }
    status.textContent = occupied.length
      ? `Horários ocupados: ${occupied.map((item) => `${item.inicio}–${item.fim}`).join(', ')}`
      : 'Sem horários ocupados neste dia.';

    startContainer.querySelectorAll('input').forEach((radio) => {
      radio.addEventListener('change', () => {
        start = radio.value;
        endContainer.replaceChildren();
        for (let value = minutes(start)+30; value <= 22*60; value += 30) {
          const text = timeString(value);
          let blocked = false;
          for (let cursor = minutes(start); cursor < value; cursor += 30) {
            if (occupied.some(({inicio, fim}) => cursor >= minutes(inicio) && cursor < minutes(fim))) blocked = true;
          }
          const crossing = crossesOccupied(start, text);
          createRadio(endContainer, 'hora_fim', text, blocked || crossing);
        }
        endContainer.querySelectorAll('input').forEach((endRadio) => {
          endRadio.addEventListener('change', () => {
            end = endRadio.value;
            updateSummary();
          });
        });
        end = '';
        updateSummary();
      });
    });
  }

  async function loadOccupied(date) {
    status.textContent = 'A carregar horários…';
    try {
      const url = new URL(horariosUrl, window.location.href);
      url.searchParams.set('data', date);
      const response = await fetch(url);
      if (!response.ok) throw new Error();
      const data = await response.json();
      occupied = Array.isArray(data.horarios) ? data.horarios : [];
    } catch {
      occupied = [];
      status.textContent = 'Não foi possível carregar os horários.';
    }
    renderTimes();
  }

  async function renderCalendar() {
    title.textContent = monthFormatter.format(new Date(viewYear, viewMonth, 1));
    const month = `${viewYear}-${String(viewMonth+1).padStart(2,'0')}`;
    let states = {};
    try {
      const url = new URL(calendarioUrl, window.location.href);
      url.searchParams.set('mes', month);
      const response = await fetch(url);
      if (response.ok) states = (await response.json()).dias || {};
    } catch {}

    grid.replaceChildren();
    const first = new Date(viewYear, viewMonth, 1);
    let mondayOffset = (first.getDay()+6)%7;
    for (let i=0;i<mondayOffset;i++) grid.append(document.createElement('span'));
    const days = new Date(viewYear, viewMonth+1, 0).getDate();
    const today = new Date();
    today.setHours(0,0,0,0);
    for (let dayNumber=1;dayNumber<=days;dayNumber++) {
      const date = new Date(viewYear, viewMonth, dayNumber);
      const iso = toIso(date);
      const state = states[iso] || (date < today ? 'indisponivel' : 'livre');
      const button = document.createElement('button');
      button.type = 'button';
      button.className = `calendar-day is-${state}`;
      button.textContent = dayNumber;
      button.dataset.date = iso;
      if (state === 'indisponivel') {
        button.disabled = true;
        button.setAttribute('aria-disabled','true');
        button.setAttribute('aria-label', `${dayNumber}, indisponível`);
      } else {
        const label = state === 'marcado' ? `${dayNumber}, com marcações` : `${dayNumber}, livre`;
        button.setAttribute('aria-label', label);
      }
      if (toIso(today) === iso) button.classList.add('is-today');
      if (selectedDate === iso) button.classList.add('is-selected');
      button.addEventListener('click', () => {
        grid.querySelectorAll('.is-selected').forEach((item) => item.classList.remove('is-selected'));
        button.classList.add('is-selected');
        selectedDate = iso;
        if (!dateInput) {
          dateInput = document.createElement('input');
          dateInput.type = 'hidden';
          dateInput.name = 'data_sessao';
          dateInput.required = true;
          form.append(dateInput);
        }
        dateInput.value = iso;
        loadOccupied(iso);
        updateSummary();
      });
      button.addEventListener('keydown', (event) => {
        let delta = null;
        if (event.key === 'ArrowLeft') delta = -1;
        if (event.key === 'ArrowRight') delta = 1;
        if (event.key === 'ArrowUp') delta = -7;
        if (event.key === 'ArrowDown') delta = 7;
        if (delta) {
          event.preventDefault();
          const available = [...grid.querySelectorAll('button:not(:disabled)')];
          const index = available.indexOf(button);
          available[index + delta]?.focus();
        }
        if (event.key === 'Home' || event.key === 'End') {
          event.preventDefault();
          const available = [...grid.querySelectorAll('button:not(:disabled)')];
          available[event.key === 'Home' ? 0 : available.length-1]?.focus();
        }
        if (event.key === 'PageUp' || event.key === 'PageDown') {
          event.preventDefault();
          form.querySelector(event.key === 'PageUp' ? '[data-calendar-prev]' : '[data-calendar-next]').click();
        }
      });
      grid.append(button);
    }
  }

  form.querySelector('[data-calendar-prev]').addEventListener('click', () => {
    const firstAllowed = new Date(now.getFullYear(), now.getMonth(), 1);
    const target = new Date(viewYear, viewMonth-1, 1);
    if (target >= firstAllowed) {
      viewYear = target.getFullYear(); viewMonth = target.getMonth(); renderCalendar();
    }
  });
  form.querySelector('[data-calendar-next]').addEventListener('click', () => {
    const target = new Date(viewYear, viewMonth+1, 1);
    const last = new Date(now.getFullYear(), now.getMonth()+12, 1);
    if (target <= last) {
      viewYear = target.getFullYear(); viewMonth = target.getMonth(); renderCalendar();
    }
  });
  form.querySelectorAll('[data-duration]').forEach((button) => {
    button.addEventListener('click', () => {
      if (!start) return;
      const candidate = timeString(minutes(start)+Number(button.dataset.duration));
      if (minutes(candidate) <= 22*60) {
        const radio = [...endContainer.querySelectorAll('input')].find((item) => item.value === candidate && !item.disabled);
        if (radio) {
          radio.checked = true;
          radio.dispatchEvent(new Event('change', {bubbles:true}));
        }
      }
    });
  });
  form.addEventListener('submit', (event) => {
    if (!dateInput || !dateInput.value || !form.querySelector('[name="hora_inicio"]:checked') || !form.querySelector('[name="hora_fim"]:checked')) {
      event.preventDefault();
      status.textContent = 'Selecione uma data, uma hora de início e uma hora de fim.';
      status.setAttribute('role','alert');
      return;
    }
    const button = form.querySelector('[data-submit]');
    button.disabled = true;
    button.classList.add('is-loading');
    button.querySelector('span').textContent = 'A enviar…';
  });
  window.addEventListener('pageshow', () => {
    form.querySelector('[data-submit]')?.removeAttribute('disabled');
  });
  renderCalendar();
  renderTimes();
});

document.querySelectorAll('[data-dashboard-stat]').forEach((element) => {
  const target = Number(element.dataset.count || 0);
  if (reducedMotion) { element.textContent = target; return; }
  const duration = 600;
  const began = performance.now();
  const tick = (now) => {
    const progress = Math.min((now-began)/duration,1);
    element.textContent = Math.round(target*progress);
    if (progress < 1) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
});
