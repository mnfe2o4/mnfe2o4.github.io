const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
global.window = {};
require('../travel/js/shared.js');
const { selectionFor, clusters } = window.TravelUI;
const pages = path.resolve(__dirname, '../travel/data/pages');

test('each detail page and gallery agree on every day and stop', () => {
  for (const file of fs.readdirSync(pages).filter(name => name.endsWith('.js') && name !== 'index.js')) {
    require(path.join(pages, file));
    const [trip] = window.TRAVEL_DATA.trips;
    assert.equal(trip.id + '.js', file);
    const all = selectionFor(trip);
    assert.deepEqual(all.photos, trip.photos);
    for (const day of trip.days) {
      const current = selectionFor(trip, day.date);
      assert.deepEqual(current.stops, new Set(day.stops));
      const selected = [...current.stops].flatMap(stop => selectionFor(trip, day.date, stop).photos);
      assert.equal(new Set(selected).size, selected.length);
      assert.deepEqual(new Set(selected), new Set(current.photos.filter(p => current.stops.has(p.stop))));
    }
  }
});

test('cluster neighboring pins transitively and preserve input order', () => {
  const points = [[0, 0], [3, 0], [6, 0], [20, 10]];
  const groups = [...clusters(points, ([x, y]) => ({x, y}), 4, 4)];
  assert.deepEqual(groups, [points.slice(0, 3), points.slice(3)]);
});

test('a day that returns to the departure station gets one marker for that station', () => {
  const trip = { days: [{date: 'a', stops: ['1','2','1']}], photos: [] };
  assert.deepEqual([...selectionFor(trip, 'a').stops], ['1', '2']);
});

test('uniform integral uses the article density and the area of the box', () => {
  const { estimateIntegral } = require('../assets/js/experiment.js');
  const points = [0.5, 0.5625, 0.5, 0.5];
  const value = estimateIntegral(2, () => points.shift());
  assert.equal(value, 32 * (1 + Math.exp(-0.5)));
});
