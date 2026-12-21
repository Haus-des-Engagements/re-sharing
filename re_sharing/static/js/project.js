/* Project specific Javascript goes here. */

/*
 * Long texts marked with data-clamp are cut after some lines. The button
 * after such a text, marked with data-clamp-toggle, shows the whole text.
 * Without JavaScript the whole text is shown.
 */
function initClampedTexts(root) {
  root.querySelectorAll("[data-clamp]").forEach(function (text) {
    var button = text.nextElementSibling;
    if (!button || !button.matches("[data-clamp-toggle]")) {
      return;
    }
    text.classList.add("clamped");
    button.hidden = text.scrollHeight <= text.clientHeight + 1;
  });
}

document.addEventListener("DOMContentLoaded", function () {
  initClampedTexts(document);
});

document.addEventListener("htmx:afterSwap", function (event) {
  initClampedTexts(event.target);
});

document.addEventListener("click", function (event) {
  var button = event.target.closest("[data-clamp-toggle]");
  if (!button) {
    return;
  }
  var clamped = button.previousElementSibling.classList.toggle("clamped");
  button.textContent = clamped
    ? button.dataset.labelMore
    : button.dataset.labelLess;
  button.setAttribute("aria-expanded", clamped ? "false" : "true");
});
