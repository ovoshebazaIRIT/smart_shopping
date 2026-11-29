(function () {
  'use strict';

  var API_BASE = 'http://127.0.0.1:8000';

  function buildUrl(query, options) {
    var params = new URLSearchParams();
    params.set('query', query);
    params.set('force_parse', options.forceParse ? 'true' : 'false');
    params.set('limit', String(options.limit || 5));
    return API_BASE + '/search?' + params.toString();
  }

  function search(query, options) {
    var settings = options || {};
    var controller = new AbortController();
    var timeout = window.setTimeout(function () {
      controller.abort();
    }, settings.timeout || (settings.forceParse ? 120000 : 4000));

    return fetch(buildUrl(query, settings), { signal: controller.signal })
      .then(function (response) {
        if (!response.ok) throw new Error('API вернул ' + response.status);
        return response.json();
      })
      .finally(function () {
        window.clearTimeout(timeout);
      });
  }

  function isAbort(error) {
    return error && (error.name === 'AbortError' || error.code === 20);
  }

  function products(query, options) {
    var settings = options || {};
    var params = new URLSearchParams();
    params.set('query', query);
    params.set('limit', String(settings.limit || 5));
    params.set('auto_parse', settings.autoParse === false ? 'false' : 'true');

    var controller = new AbortController();
    var timeout = window.setTimeout(function () {
      controller.abort();
    }, settings.timeout || 150000);

    return fetch(API_BASE + '/products?' + params.toString(), { signal: controller.signal })
      .then(function (response) {
        if (!response.ok) throw new Error('API вернул ' + response.status);
        return response.json();
      })
      .finally(function () {
        window.clearTimeout(timeout);
      });
  }

  function catalog(page, limit) {
    var params = new URLSearchParams();
    params.set('page', String(page || 1));
    params.set('limit', String(limit || 12));

    return fetch(API_BASE + '/catalog?' + params.toString())
      .then(function (response) {
        if (!response.ok) throw new Error('API вернул ' + response.status);
        return response.json();
      });
  }

  window.US = window.US || {};
  window.US.api = {
    base: API_BASE,
    search: search,
    products: products,
    catalog: catalog,
    isAbort: isAbort,
  };
})();
