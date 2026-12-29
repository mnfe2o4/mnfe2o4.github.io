(() => {
  'use strict';

  const scripts = new Map();
  function loadScript(src) {
    if (!scripts.has(src)) {
      scripts.set(src, new Promise((resolve, reject) => {
        const script = document.createElement('script');
        script.src = src;
        script.onload = resolve;
        script.onerror = () => {
          scripts.delete(src);
          reject(new Error('无法加载 ' + src));
        };
        document.head.append(script);
      }));
    }
    return scripts.get(src);
  }

  const osmAttribution = '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors';

  // No offline script is requested until local preview, explicit selection or tile failure.
  function offlineMap(map, trip, message) {
    map.createPane('offline-base').style.zIndex = '190';
    map.createPane('offline-labels').style.zIndex = '250';
    const labels = L.layerGroup();
    for (const [name, lat, lon] of [
      ['温哥华', 49.28, -123.13], ['西雅图', 47.60, -122.33], ['洛杉矶', 34.05, -118.25],
      ['Riverside', 33.98, -117.3755], ['盐湖城', 40.76, -111.89], ['黄石国家公园', 44.65, -110.60]
    ]) {
      const icon = L.divIcon({
        className: 'basemap-city-label', html: '<span>' + name + '</span>',
        iconSize: [85, 18], iconAnchor: [-15, -12]
      });
      L.marker([lat, lon], { pane: 'offline-labels', interactive: false, keyboard: false, icon }).addTo(labels);
    }
    const options = {
      pane: 'offline-base', interactive: false, renderer: L.canvas({ pane: 'offline-base' }),
      style(feature) {
        switch (feature.properties.kind) {
          case 'land': return { color: '#b5c9c4', weight: 0.8, fillColor: '#f0efe5', fillOpacity: 1 };
          case 'lake': return { color: '#afcdd6', weight: 0.7, fillColor: '#d9e9ee', fillOpacity: 1 };
          default: return { color: '#a8cbd7', weight: 1, opacity: 0.8 };
        }
      },
      attribution: '<a href="https://www.naturalearthdata.com/about/terms-of-use/" target="_blank" rel="noopener">Natural Earth</a> · 地理简图'
    };
    const region = trip?.offlineRegion || 'offline-map';
    let layer, wrapped, displayed, notice, revision = 0;

    function clear() {
      layer?.remove();
      wrapped?.remove();
      displayed = wrapped = layer = null;
    }

    // A pan, zoom or mode switch during a download invalidates the previous view.
    async function refresh() {
      const request = ++revision;
      const center = map.getCenter();
      const lon = ((center.lng + 180) % 360 + 360) % 360 - 180;
      let source;
      if (map.getZoom() >= 6) {
        if (!window.TRAVEL_OFFLINE_MAP) {
          try {
            await loadScript('data/' + region + '.js');
          } catch {
            // A missing regional file can still fall back to the world map.
          }
        }
        if (request !== revision) return;
        const bounds = window.TRAVEL_OFFLINE_MAP?.bounds;
        if (bounds && lon >= bounds[0] && lon <= bounds[2] &&
            center.lat >= bounds[1] && center.lat <= bounds[3]) {
          source = window.TRAVEL_OFFLINE_MAP;
        }
      }
      if (!source) {
        if (!window.TRAVEL_OFFLINE_WORLD) {
          try {
            await loadScript('data/offline-world.js');
          } catch {
            // Keep the markers and route layers if neither basemap is available.
          }
        }
        if (request !== revision) return;
        source = window.TRAVEL_OFFLINE_WORLD;
      }
      if (!source) {
        message.textContent = '离线地理简图加载失败，仍可查看地点和路线。';
        return;
      }
      message.textContent = notice;
      if (source === displayed) return;
      clear();
      displayed = source;
      layer = L.geoJSON(source, options).addTo(map);
      if (trip?.mapLongitudeOrigin !== undefined && source === window.TRAVEL_OFFLINE_WORLD) {
        wrapped = L.geoJSON(source, {
          ...options, coordsToLatLng: point => L.latLng(point[1], point[0] - 360)
        }).addTo(map);
      }
    }

    return {
      show(text) {
        notice = text;
        message.textContent = '正在加载离线地理简图…';
        labels.addTo(map);
        map.on('moveend', refresh);
        refresh();
      },
      hide() {
        revision++;
        map.off('moveend', refresh);
        labels.remove();
        clear();
      }
    };
  }

  function setupBasemap(map, container, data, trip) {
    if (trip?.routes.some(route => route.status === 'road-reconstruction')) {
      map.attributionControl.addAttribution('路线 ' + osmAttribution);
    }
    if (data.hasRouteSources) map.attributionControl.addAttribution('<a href="map-sources.html">线路资料</a>');
    const online = /^https?:$/.test(location.protocol);
    let message = container.parentElement.querySelector('.map-message');
    if (!message) {
      message = document.createElement('p');
      message.className = 'map-message';
      message.setAttribute('aria-live', 'polite');
      container.insertAdjacentElement('afterend', message);
    }

    const select = document.createElement('select');
    select.setAttribute('aria-label', '选择地图底图');
    select.add(new Option('离线地理简图', 'offline'));
    const streets = new Option(online ? '在线街道图' : '在线街道图（需HTTP预览）', 'online');
    streets.disabled = !online;
    select.add(streets);
    const control = L.control({ position: 'topright' });
    control.onAdd = () => {
      const box = L.DomUtil.create('div', 'basemap-control');
      const label = document.createElement('label');
      label.textContent = '底图 ';
      label.append(select);
      box.append(label);
      L.DomEvent.disableClickPropagation(box);
      L.DomEvent.disableScrollPropagation(box);
      return box;
    };
    control.addTo(map);

    let offline, tiles, timeout;
    function showOffline(failed) {
      clearTimeout(timeout);
      tiles?.remove();
      tiles = null;
      select.value = 'offline';
      offline ??= offlineMap(map, trip, message);
      if (failed) offline.show('在线底图暂不可用，已显示离线地理简图。');
      else if (online) offline.show('离线地理简图不含详细街道；地点与路线仍可查看。');
      else offline.show('本地文件模式：使用离线地理简图。在线街道图需通过本地预览或网站地址打开。');
    }

    function showOnline() {
      offline?.hide();
      message.textContent = '';
      select.value = 'online';
      const layer = L.tileLayer(data.map.tileUrl, { maxZoom: 19, attribution: osmAttribution });
      tiles = layer;
      // Wait for the tile batch, so one broken tile doesn't replace a working map.
      let successes, failures;
      function fallback() {
        if (tiles === layer && successes === 0) showOffline(true);
      }
      layer.on('loading', () => {
        successes = failures = 0;
        clearTimeout(timeout);
        timeout = setTimeout(fallback, 12000);
      });
      layer.on('tileload', () => { successes++; });
      layer.on('tileerror', () => { failures++; });
      layer.on('load', () => {
        if (tiles !== layer) return;
        clearTimeout(timeout);
        if (failures && !successes) timeout = setTimeout(fallback, 0);
      });
      layer.addTo(map);
    }
    select.addEventListener('change', () => {
      if (online && select.value === 'online') showOnline();
      else showOffline(false);
    });
    if (online) showOnline();
    else showOffline(false);
  }

  function watchMap(id, data, trip, ready) {
    const container = document.getElementById(id);
    let observer, started = false;
    async function start() {
      if (started) return;
      started = true;
      observer?.disconnect();
      try {
        if (!window.L) await loadScript('vendor/leaflet/leaflet.js');
        const map = L.map(container, {
          scrollWheelZoom: false, zoomControl: false, zoomSnap: 0.5,
          zoomAnimation: false, markerZoomAnimation: false, fadeAnimation: false
        });
        L.control.zoom({ position: 'bottomright' }).addTo(map);
        ready(map); // Establish the current bounds before requesting any basemap.
        setupBasemap(map, container, data, trip);
      } catch (error) {
        console.warn('互动地图暂不可用', error);
        container.textContent = '互动地图暂不可用。可继续阅读下方的地点、每日行程与照片。';
        container.classList.add('map-unavailable');
        document.querySelectorAll('.map-toolbar, .map-photo-control').forEach(el => { el.hidden = true; });
      }
    }
    if ('IntersectionObserver' in window) {
      observer = new IntersectionObserver(entries => {
        if (entries.some(entry => entry.isIntersecting)) start();
      });
      observer.observe(container);
    } else start();
    return start;
  }

  window.TravelUI.watchMap = watchMap;
})();
