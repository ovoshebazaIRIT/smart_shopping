(function () {
  'use strict';

  var products = {};
  var order = [];

  function set(items) {
    products = {};
    order = [];
    (items || []).forEach(function (item) {
      products[item.id] = item;
      order.push(item.id);
    });
  }

  function get(id) {
    return products[id] || null;
  }

  function list() {
    return order.map(function (id) { return products[id]; });
  }

  function count() {
    return order.length;
  }

  window.US = window.US || {};
  window.US.live = {
    set: set,
    get: get,
    list: list,
    count: count,
  };
})();
