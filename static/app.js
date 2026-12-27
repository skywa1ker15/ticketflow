// Apply a filter as soon as a dropdown changes. The Filter button still works without JavaScript.
const filters = document.getElementById("filters");
filters?.addEventListener("change", (event) => {
  if (event.target.matches("select")) filters.requestSubmit();
});
