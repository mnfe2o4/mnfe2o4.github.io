(() => {
  'use strict';
  const { escapeHTML, clusters } = window.TravelUI;

  const colours = {
    car: '#225e79', taxi: '#ac7848', charter: '#ac7848', coach: '#ac7848',
    unknown: '#7b8d99', transit: '#7b8d99', bus: '#738b9b', walk: '#8d9b91',
    bike: '#a87743', ferry: '#2585a7', boat: '#2585a7', cablecar: '#a87743',
    flight: '#866b9a', train: '#47726e', activity: '#99845f'
  };
  const dashedStatus = ['schematic', 'transfer-schematic', 'transit-alignment', 'flight-connection'];

  function routeNote(route) {
    if (route.mapNote) return route.mapNote;
    if (route.status === 'road-reconstruction') return '自驾路段示意。';
    if (route.mode === 'flight') return '机场间航班连接，非实际飞行轨迹。';
    if (route.inferred) return '线路走向为推定示意，未记录的细节保留为空。';
    if (route.geometryKind === 'station-chain') return '按途经站点连接，区间走向为示意。';
    if (route.status === 'transit-alignment') return '沿公共交通线路走向绘制，非连续定位轨迹。';
    if (route.mode === 'ferry') return '轮渡航线示意。';
    if (route.mode === 'bike') return '骑行路线示意。';
    return '行程接续示意。';
  }

  function drawRoute(layer, route, points) {
    const dashed = dashedStatus.includes(route.status) || ['walk', 'bike'].includes(route.mode);
    const line = L.polyline(points, {
      color: colours[route.mode] || colours.transit, weight: route.mode === 'ferry' ? 4 : 3,
      opacity: 0.85, dashArray: dashed ? '6 7' : null, lineCap: 'round'
    }).addTo(layer);
    const label = escapeHTML(route.label);
    line.bindTooltip(label, { sticky: true, direction: 'top' });
    line.bindPopup('<strong>' + label + '</strong><p>' + escapeHTML(routeNote(route)) + '</p>');
    if (route.mode !== 'ferry') return;
    const [a, b] = points.slice(-2);
    const rotation = Math.atan2(b[1] - a[1], b[0] - a[0]) * 180 / Math.PI;
    const icon = L.divIcon({
      className: 'ferry-direction',
      html: '<span style="display:block;transform:rotate(' + rotation + 'deg)">▲</span>',
      iconSize: [20, 20], iconAnchor: [10, 10]
    });
    L.marker([(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], { interactive: false, keyboard: false, icon }).addTo(layer);
  }

  function drawPhotos(layer, group, point, places, openPhoto) {
    const photo = group[0];
    const label = photo.locationLabel || places.get(photo.stop).name;
    const single = group.length === 1;
    const title = single ? '查看照片：' + photo.caption : label + ' · ' + group.length + ' 张照片';
    const badge = single ? '' : '<span class="map-photo-count">' + group.length + '</span>';
    const icon = L.divIcon({
      className: 'map-photo-marker', html: '<img src="' + escapeHTML(photo.small) + '" alt="">' + badge,
      iconSize: [96, 72], iconAnchor: [-10, 78], tooltipAnchor: [58, -78], popupAnchor: [58, -78]
    });
    const marker = L.marker(point, { icon, title, alt: title, keyboard: true, zIndexOffset: 500 }).addTo(layer);
    const tooltip = single ? photo.caption + ' · ' + label + (photo.mapLocationType === 'place' ? '（景点范围）' : '') : title;
    marker.bindTooltip(escapeHTML(tooltip), { direction: 'top', offset: [0, -6] });
    if (single) {
      marker.on('click', () => openPhoto(photo.id));
      return;
    }
    const thumbs = group.map(item =>
      '<button type="button" data-photo="' + escapeHTML(item.id) + '" aria-label="查看大图：' + escapeHTML(item.caption) +
      '"><img src="' + escapeHTML(item.small) + '" alt="' + escapeHTML(item.caption) + '" loading="lazy"></button>'
    ).join('');
    marker.bindPopup('<div class="map-photo-popup-grid">' + thumbs + '</div><p>' + group.length + ' 张照片 · 点击查看大图</p>', {
      className: 'map-photo-popup', maxWidth: 280, autoPan: true,
      autoPanPaddingTopLeft: [12, 95], autoPanPaddingBottomRight: [12, 12]
    });
  }

  function createTripMap(map, trip, places, selectStop, openPhoto) {
    const routeLayer = L.featureGroup().addTo(map);
    const markerLayer = L.featureGroup().addTo(map);
    const photoLayer = L.layerGroup().addTo(map);
    const markers = new Map();
    const hint = document.getElementById('map-photo-hint');
    let selection, showPhotos;
    const focus = trip.mapFocus.map(mapPoint);

    // Use a single continuous longitude range for trips crossing the date line.
    function mapPoint(point) {
      const origin = trip.mapLongitudeOrigin;
      if (origin === undefined) return point;
      return [point[0], point[1] + 360 * Math.round((origin - point[1]) / 360)];
    }

    function renderPhotos() {
      photoLayer.clearLayers();
      const photos = selection.photos.filter(photo => photo.mapCoordinates);
      if (!showPhotos) hint.textContent = '';
      else if (!photos.length) hint.textContent = '暂无照片位置';
      else if (map.getZoom() < 10) hint.textContent = '放大地图查看照片';
      else {
        const groups = clusters(photos, photo => map.project(mapPoint(photo.mapCoordinates)), 120, 92);
        for (const group of groups) {
          drawPhotos(photoLayer, group, mapPoint(group[0].mapCoordinates), places, openPhoto);
        }
        hint.textContent = '点击缩略图查看大图';
      }
    }

    function drawDay(fit) {
      routeLayer.clearLayers();
      markerLayer.clearLayers();
      markers.clear();
      const bounds = L.latLngBounds([]);
      for (const route of trip.routes) {
        if (selection.day !== 'all' && route.day !== selection.day) continue;
        const points = route.coordinates.map(mapPoint);
        drawRoute(routeLayer, route, points);
        for (const point of points) bounds.extend(point);
      }
      const photographed = new Set(trip.photos
        .filter(photo => selection.day === 'all' || photo.date === selection.day)
        .map(photo => photo.stop));
      for (const id of selection.stops) {
        const place = places.get(id);
        if (!place?.coordinates) continue;
        const point = mapPoint(place.coordinates);
        bounds.extend(point);
        const icon = L.divIcon({
          className: 'map-number', html: '<span>' + place.index + '</span>',
          iconSize: [27, 27], iconAnchor: [13, 13]
        });
        const marker = L.marker(point, { title: place.name, alt: place.name, keyboard: true, icon }).addTo(markerLayer);
        const link = photographed.has(id)
          ? '<button type="button" class="popup-photo-link" data-gallery-stop="' + escapeHTML(id) + '">看这里的照片 →</button>'
          : '';
        marker.bindPopup('<strong>' + escapeHTML(place.name) + '</strong><p>' + escapeHTML(place.note || '') + '</p>' + link);
        marker.on('click', () => selectStop(id));
        markers.set(id, marker);
      }
      if (fit) {
        map.stop();
        if (bounds.isValid()) map.fitBounds(bounds, { padding: [36, 40], maxZoom: 13, animate: false });
        else map.fitBounds(focus, { padding: [22, 22], animate: false });
      }
    }

    function update(next, view, photosEnabled) {
      const initial = !selection;
      const dayChanged = initial || selection.day !== next.day;
      selection = next;
      showPhotos = photosEnabled;
      // Avoid a second redraw when our own fitBounds triggers a zoom event.
      map.off('zoomend', renderPhotos);
      if (dayChanged || view === 'fit') drawDay(initial || view === 'fit');
      for (const [id, marker] of markers) {
        marker.getElement()?.classList.toggle('active', id === selection.stop);
      }
      if (view === 'stop' && markers.has(selection.stop)) {
        const marker = markers.get(selection.stop);
        map.stop();
        map.setView(marker.getLatLng(), Math.max(map.getZoom(), 12), { animate: false });
        marker.openPopup();
      } else if (view === 'focus') {
        map.stop();
        map.fitBounds(focus, { padding: [20, 20], animate: false });
      }
      map.on('zoomend', renderPhotos);
      renderPhotos();
    }
    return { update };
  }

  window.TravelUI.createTripMap = createTripMap;
})();
