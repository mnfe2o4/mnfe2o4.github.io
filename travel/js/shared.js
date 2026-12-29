// Ordered classic scripts keep the journals usable when opened directly from disk.
(() => {
  'use strict';

  const escapeHTML = value => String(value).replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[char]);

  // Group overlapping marker rectangles, including chains of overlapping pairs.
  function clusters(items, project, width, height) {
    const points = items.map(project);
    const parents = items.map((_, index) => index);
    function root(index) {
      while (parents[index] !== index) {
        parents[index] = parents[parents[index]];
        index = parents[index];
      }
      return index;
    }
    for (let a = 0; a < points.length; a++) {
      for (let b = 0; b < a; b++) {
        if (Math.abs(points[a].x - points[b].x) < width &&
            Math.abs(points[a].y - points[b].y) < height) {
          parents[root(a)] = root(b);
        }
      }
    }
    const groups = new Map();
    items.forEach((item, index) => {
      const key = root(index);
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(item);
    });
    return groups.values();
  }

  // The map, gallery and lightbox consume the same selection, including its order.
  function selectionFor(trip, day = 'all', stop = null) {
    const entry = trip.days.find(item => item.date === day);
    const stops = new Set(entry ? entry.stops : trip.stops.map(item => item.id));
    const photos = trip.photos.filter(photo =>
      (day === 'all' || photo.date === day) && (!stop || photo.stop === stop));
    return { day, entry, stop, stops, photos };
  }

  window.TravelUI = { escapeHTML, clusters, selectionFor };
})();
