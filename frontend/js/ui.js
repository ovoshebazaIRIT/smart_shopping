(function () {
  'use strict';

  var f = null;
  var data = null;

  function init() {
    f = window.US.format;
    data = window.US.data;
  }

  function esc(value) {
    return String(value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function row(label, value) {
    return '<div><dt>' + esc(label) + '</dt><dd>' + esc(value) + '</dd></div>';
  }

  function productCard(view, options) {
    if (!f) init();
    var settings = options || {};
    var product = view.product;
    var isLive = Boolean(settings.live);

    var category = product.category ? data.CATEGORY_BY_ID[product.category] : null;
    var categoryTitle = category ? category.title : 'Товар';

    var fav = window.US.store.isFavorite(product.id);
    var deliveryText = view.bestOffer && view.bestOffer.offer.deliveryCost !== null
      ? f.delivery(view.bestOffer.offer.deliveryCost) + ', ' +
        f.days(view.bestOffer.offer.deliveryDays)
      : 'уточняется';
    var ratingText = product.rating === null || product.rating === undefined
      ? '—'
      : product.rating.toFixed(1);

    var openAttr = isLive
      ? ' data-live-open="' + esc(product.id) + '"'
      : ' data-open="' + esc(product.id) + '"';

    return (
      '<article class="card' + (settings.recommended ? ' card--recommended' : '') + '">' +
      '<div class="card__head">' +
      '<span class="card__category">' + esc(categoryTitle) + '</span>' +
      (settings.recommended ? '<span class="card__label">Рекомендуем</span>' : '') +
      '</div>' +
      '<button type="button" class="card__title"' + openAttr + '>' +
      esc(product.title) +
      '</button>' +
      '<p class="card__specs">' + esc(product.specs.slice(0, 3).join(' · ')) + '</p>' +
      '<dl class="card__rows">' +
      row('Цена', 'от ' + f.price(view.minPrice)) +
      row('Предложений', String(view.offerCount)) +
      row('Доставка', deliveryText) +
      row('Рейтинг', ratingText) +
      '</dl>' +
      '<div class="card__actions">' +
      '<button type="button" class="button button--small"' + openAttr + '>Подробнее</button>' +
      '<button type="button" class="button button--small' + (fav ? ' button--active' : '') + '"' +
      ' data-fav="' + esc(product.id) + '" aria-pressed="' + (fav ? 'true' : 'false') + '">' +
      (fav ? 'В избранном' : 'В избранное') +
      '</button>' +
      '</div>' +
      '</article>'
    );
  }

  function skeletonCard() {
    return (
      '<div class="card card--skeleton" aria-hidden="true">' +
      '<span class="skeleton skeleton--xs"></span>' +
      '<span class="skeleton skeleton--lg"></span>' +
      '<span class="skeleton skeleton--sm"></span>' +
      '<span class="skeleton skeleton--xs"></span>' +
      '<span class="skeleton skeleton--row"></span>' +
      '<span class="skeleton skeleton--row"></span>' +
      '<span class="skeleton skeleton--row"></span>' +
      '<span class="skeleton skeleton--row"></span>' +
      '<span class="skeleton skeleton--button"></span>' +
      '</div>'
    );
  }

  function skeletons(count, keyPrefix) {
    var html = '';
    for (var i = 0; i < count; i += 1) {
      html += skeletonCard();
    }
    return html;
  }

  function bindCards(container) {
    container.addEventListener('click', function (event) {
      var favButton = event.target.closest('[data-fav]');
      if (favButton) {
        window.US.store.toggle(favButton.getAttribute('data-fav'));
        return;
      }
      var openButton = event.target.closest('[data-open]');
      if (openButton) {
        window.US.router.setParam('product', openButton.getAttribute('data-open'));
      }
    });
  }

  window.US = window.US || {};
  window.US.ui = {
    esc: esc,
    productCard: productCard,
    skeletons: skeletons,
    bindCards: bindCards,
  };
})();
