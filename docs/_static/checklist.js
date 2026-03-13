/**
 * Make task-list checkboxes interactive and persist state in localStorage.
 * Used on the Workflow Checklist page so users can check off items.
 */
(function () {
  var STORAGE_KEY_PREFIX = "aif-workflow-checklist-";

  function getStorageKey() {
    return STORAGE_KEY_PREFIX + (window.location.pathname || "workflow-checklist");
  }

  function getCheckboxes() {
    return document.querySelectorAll(".task-list-item-checkbox");
  }

  function loadState() {
    try {
      var raw = localStorage.getItem(getStorageKey());
      return raw ? JSON.parse(raw) : [];
    } catch (e) {
      return [];
    }
  }

  function saveState(checked) {
    try {
      localStorage.setItem(getStorageKey(), JSON.stringify(checked));
    } catch (e) {}
  }

  function init() {
    var checkboxes = getCheckboxes();
    if (!checkboxes.length) return;

    var state = loadState();

    checkboxes.forEach(function (cb, index) {
      cb.removeAttribute("disabled");
      if (state[index]) cb.checked = true;

      cb.addEventListener("change", function () {
        var boxes = getCheckboxes();
        var checked = Array.from(boxes).map(function (b) { return b.checked; });
        saveState(checked);
      });
    });

    // Persist initial state in case we just restored
    var checked = Array.from(checkboxes).map(function (b) { return b.checked; });
    saveState(checked);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
