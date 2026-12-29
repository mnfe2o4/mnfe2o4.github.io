(() => {
  'use strict';

  const data = window.TRAVEL_DATA;
  const ui = window.TravelUI;
  if (!data || !ui) return;
  const page = document.body.dataset.page;
  if (page === 'index') {
    ui.setupOverview(data);
    return;
  }
  const trip = data.trips.find(item => item.id === page);
  if (!trip) return;

  const places = new Map(trip.stops.map((stop, i) => [stop.id, { ...stop, index: i + 1 }]));
  const gallery = ui.createGallery(trip, places);
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  const panel = document.querySelector('.itinerary-panel');
  const days = document.querySelectorAll('.day-controls [data-day]');
  const rows = document.querySelectorAll('[data-stop-row]');
  const stopButtons = document.querySelectorAll('.stop-button');
  const summary = document.getElementById('route-active-summary');
  const hint = document.getElementById('route-day-summary');
  let selection, map;
  let photosEnabled = true;
  let pendingView = 'fit';

  function scrollTo(selector) {
    document.querySelector(selector)?.scrollIntoView({
      behavior: reducedMotion.matches ? 'instant' : 'smooth', block: 'start'
    });
  }

  function renderMap(view) {
    if (map) map.update(selection, view, photosEnabled);
    else if (view !== 'keep') pendingView = view;
  }

  function select(day, stop, view) {
    const next = ui.selectionFor(trip, day, stop);
    if (day !== 'all' && !next.entry) return;
    if (stop && !next.stops.has(stop)) return;
    selection = next;
    days.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.day === day)));
    rows.forEach(row => { row.hidden = !selection.stops.has(row.dataset.stopRow); });
    stopButtons.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.stop === stop)));
    const { entry } = selection;
    summary.textContent = entry ? day.replace(/-/g, '.') + ' · ' + entry.title : '';
    hint.textContent = entry ? entry.summary : '点击地点，在地图上定位。';
    if (day === 'all' && !stop) panel.scrollTop = 0;
    gallery.update(selection);
    renderMap(view);
  }

  // Filters and the gallery work before Leaflet starts, and if the library fails.
  select('all', null, 'fit');
  const ensureMap = ui.watchMap('trip-map', data, trip, instance => {
    map = ui.createTripMap(instance, trip, places, id => select(selection.day, id, 'keep'), gallery.open);
    renderMap(pendingView);
  });

  document.addEventListener('click', event => {
    const button = event.target.closest('button');
    if (!button) return;
    const { day, showGallery, photo, galleryStop, stop, stopDay, mapAction } = button.dataset;
    if (day) select(day, null, 'fit');
    else if (showGallery) {
      select(showGallery, null, 'fit');
      scrollTo('#gallery');
    } else if (button.id === 'gallery-reset') select('all', null, 'keep');
    else if (photo) gallery.open(photo);
    else if (galleryStop) {
      select(selection.day, galleryStop, 'keep');
      scrollTo('#gallery');
    } else if (stop) {
      select(stopDay || selection.day, stop, 'stop');
      if (stopDay) scrollTo('#route');
    } else if (mapAction) {
      if (mapAction === 'all') select('all', null, 'fit');
      else if (mapAction === 'photos') {
        photosEnabled = !photosEnabled;
        button.setAttribute('aria-pressed', String(photosEnabled));
        renderMap('keep');
      } else if (mapAction === 'focus') renderMap('focus');
      ensureMap();
    }
  });

  function openSection(hash) {
    if (hash === '#transit') {
      const transit = document.getElementById('transit');
      if (transit) transit.open = true;
    }
    if (hash === '#days' || hash.startsWith('#day-')) {
      document.querySelector('.days-fold').open = true;
    }
  }
  document.querySelectorAll('.trip-anchor-nav a').forEach(link => {
    link.addEventListener('click', () => openSection(link.hash));
  });
  window.addEventListener('hashchange', () => openSection(location.hash));
  openSection(location.hash);
})();
