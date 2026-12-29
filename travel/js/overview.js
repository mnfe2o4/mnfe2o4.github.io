(() => {
  'use strict';
  const { escapeHTML, clusters, watchMap } = window.TravelUI;

  function setupOverview(data) {
    let map, markers;
    let trips = data.trips;

    function draw() {
      markers.clearLayers();
      const groups = clusters(trips, trip => map.project(trip.overviewCoordinates), 210, 55);
      for (const group of groups) {
        const countries = new Set(group.map(trip => trip.country));
        const prefix = countries.size === 1 ? group[0].country + ' · ' : '';
        const title = group.length === 1 ? group[0].title : prefix + group.length + ' 次旅行';
        const icon = L.divIcon({
          className: 'overview-pin',
          html: '<span>' + escapeHTML(title) + ' ↗</span>',
          iconSize: [1, 36], iconAnchor: [0, 18]
        });
        const links = group.map(trip =>
          '<p><a href="' + escapeHTML(trip.id) + '.html">' + escapeHTML(trip.title) +
          '</a><br><small>' + escapeHTML(trip.dateLabel) + '</small></p>');
        L.marker(group[0].overviewCoordinates, { icon, title }).addTo(markers)
          .bindPopup(links.join(''), { maxHeight: 260, maxWidth: 280 });
      }
    }

    function fit() {
      if (!map || !trips.length) return;
      const bounds = trips.map(trip => trip.overviewCoordinates);
      map.stop();
      if (bounds.length === 1) map.setView(bounds[0], 6, { animate: false });
      else map.fitBounds(bounds, { padding: [65, 55], maxZoom: 5, animate: false });
      draw();
    }

    const filters = document.querySelectorAll('[data-country]');
    filters.forEach(button => button.addEventListener('click', () => {
      const country = button.dataset.country;
      document.querySelectorAll('[data-trip-country]').forEach(card => {
        card.hidden = country !== 'all' && card.dataset.tripCountry !== country;
      });
      filters.forEach(item => item.setAttribute('aria-pressed', String(item === button)));
      trips = data.trips.filter(trip => country === 'all' || trip.country === country);
      fit();
    }));

    watchMap('overview-map', data, null, instance => {
      map = instance;
      markers = L.featureGroup().addTo(map);
      fit();
      map.on('zoomend', draw);
    });
  }

  window.TravelUI.setupOverview = setupOverview;
})();
