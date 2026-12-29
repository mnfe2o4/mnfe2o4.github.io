(() => {
  'use strict';

  function createGallery(trip, places) {
    const figures = Array.from(document.querySelectorAll('.gallery-item'), figure => ({
      figure, id: figure.querySelector('[data-photo]').dataset.photo
    }));
    const filter = document.getElementById('gallery-filter');
    const count = document.getElementById('gallery-count');
    const reset = document.getElementById('gallery-reset');
    const empty = document.querySelector('.gallery-empty');
    let visiblePhotos;

    function update({ day, stop, photos }) {
      visiblePhotos = photos;
      const ids = new Set(photos.map(photo => photo.id));
      for (const { figure, id } of figures) figure.hidden = !ids.has(id);
      count.textContent = photos.length + ' 张照片';
      const labels = [];
      if (day !== 'all') labels.push(day.replace(/-/g, '.'));
      if (stop) labels.push(places.get(stop).name);
      filter.textContent = labels.length ? '当前查看：' + labels.join(' · ') : '';
      reset.hidden = !labels.length;
      empty.hidden = photos.length > 0;
      empty.textContent = stop ? '这个地点暂无照片。' : '这一天暂无照片。';
    }

    const dialog = document.querySelector('.photo-dialog');
    const image = dialog.querySelector('.lightbox-image');
    const close = dialog.querySelector('.lightbox-close');
    const prev = dialog.querySelector('.lightbox-prev');
    const next = dialog.querySelector('.lightbox-next');
    let photos, index, previousFocus;

    function show(delta) {
      index = (index + delta + photos.length) % photos.length;
      const photo = photos[index];
      image.src = photo.large;
      image.alt = photo.caption;
      dialog.querySelector('.lightbox-caption').textContent = photo.caption;
      const location = photo.locationLabel || places.get(photo.stop).name;
      const date = [photo.date.replace(/-/g, '.'), photo.time].filter(Boolean).join(' ');
      dialog.querySelector('.lightbox-meta').textContent = date + ' · ' + location;
      document.getElementById('photo-counter').textContent = (index + 1) + ' / ' + photos.length;
      prev.disabled = next.disabled = photos.length < 2;
    }

    function open(id) {
      // Day previews may link to photos outside the active gallery filter.
      photos = visiblePhotos.some(photo => photo.id === id) ? visiblePhotos : trip.photos;
      index = photos.findIndex(photo => photo.id === id);
      if (index < 0) return;
      previousFocus = document.activeElement;
      show(0);
      if (!dialog.open) dialog.showModal();
      document.body.classList.add('photo-open');
      close.focus();
    }

    close.addEventListener('click', () => dialog.close());
    prev.addEventListener('click', () => show(-1));
    next.addEventListener('click', () => show(1));
    dialog.addEventListener('keydown', event => {
      if (event.key === 'ArrowRight') show(1);
      if (event.key === 'ArrowLeft') show(-1);
    });
    dialog.addEventListener('click', event => {
      if (event.target === dialog) dialog.close();
    });
    dialog.addEventListener('close', () => {
      document.body.classList.remove('photo-open');
      if (previousFocus?.isConnected) previousFocus.focus();
    });
    return { update, open };
  }

  window.TravelUI.createGallery = createGallery;
})();
