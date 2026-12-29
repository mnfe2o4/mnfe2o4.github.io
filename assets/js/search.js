(() => {
  const form = document.querySelector('#article-filters');
  const results = document.querySelector('#search-count');
  const cards = [...document.querySelectorAll('#works [data-slug]')];
  const index = window.ARTICLE_SEARCH;
  if (!form || !index) return;
  const {q, category} = form.elements;
  function update() {
    const terms = q.value.trim().normalize('NFKC').toLowerCase().split(/\s+/).filter(Boolean);
    let total = 0;
    for (const card of cards) {
      const text = index[card.dataset.slug] || '';
      const match = (!category.value || card.dataset.category === category.value)
        && terms.every(term => text.includes(term));
      card.hidden = !match;
      if (match) total++;
    }
    results.hidden = !terms.length && !category.value;
    results.textContent = total ? '找到 ' + total + ' 篇文章' : '没有找到匹配的文章，请更换关键词或重置筛选。';
  }
  form.addEventListener('submit', event => { event.preventDefault(); update(); });
  form.addEventListener('input', update);
  form.addEventListener('change', update);
  form.addEventListener('reset', () => requestAnimationFrame(update));
  form.hidden = false;
  update();
})();
