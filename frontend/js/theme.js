(function () {
  'use strict';

  var STORAGE_KEY = 'umnyi-shop:theme';

  function systemTheme() {
    if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
      return 'dark';
    }
    return 'light';
  }

  function storedTheme() {
    try {
      return window.localStorage.getItem(STORAGE_KEY);
    } catch (error) {
      return null;
    }
  }

  function current() {
    return document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
  }

  function updateButtons() {
    var theme = current();
    var buttons = document.querySelectorAll('[data-theme-toggle]');
    for (var i = 0; i < buttons.length; i += 1) {
      buttons[i].setAttribute('aria-pressed', theme === 'dark' ? 'true' : 'false');
      buttons[i].setAttribute(
        'aria-label',
        theme === 'dark' ? 'Включить светлую тему' : 'Включить тёмную тему',
      );
      buttons[i].setAttribute('title', theme === 'dark' ? 'Светлая тема' : 'Тёмная тема');
    }
  }

  function apply(theme, persist) {
    document.documentElement.setAttribute('data-theme', theme);
    if (persist) {
      try {
        window.localStorage.setItem(STORAGE_KEY, theme);
      } catch (error) {
      }
    }
    updateButtons();
  }

  function init() {
    var saved = storedTheme();
    apply(saved === 'dark' || saved === 'light' ? saved : systemTheme(), false);
  }

  function toggle() {
    apply(current() === 'dark' ? 'light' : 'dark', true);
  }

  window.US = window.US || {};
  window.US.theme = {
    init: init,
    toggle: toggle,
    current: current,
    apply: apply,
  };
})();
