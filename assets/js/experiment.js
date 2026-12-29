// Uniform Monte Carlo example from articles/monte_carlo.html#target.
function estimateIntegral(size, random = Math.random) {
  let total = 0;
  for (let i = 0; i < size; i++) {
    const x = 8 * random() - 4;
    const y = 8 * random() - 4;
    total += Math.exp(-0.5 * (x * x + (2 * y + x * x - 1) ** 2));
  }
  return 64 * total / size;
}

if (typeof document !== 'undefined') {
  const demo = document.querySelector('.experiment');
  if (demo) {
    demo.querySelector('button').addEventListener('click', () => {
      const size = Number(demo.querySelector('select').value);
      if (![100, 10000, 100000].includes(size)) return;
      const value = estimateIntegral(size);
      demo.querySelector('output').textContent =
        '本轮估计 ' + value.toFixed(5) + '，与 π 相差 ' + Math.abs(value - Math.PI).toFixed(5) + '。';
    });
    demo.hidden = false;
  }
  // Retain the text link and the accessible name if a preview fails to load.
  for (const image of document.querySelectorAll('.travel-preview')) {
    const fallback = () => {
      image.parentElement.textContent = image.alt;
    };
    image.addEventListener('error', fallback, { once: true });
    if (image.complete && !image.naturalWidth) fallback();
  }
} else if (typeof module !== 'undefined') {
  module.exports = { estimateIntegral };
}
