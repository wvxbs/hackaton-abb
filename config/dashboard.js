const search = document.querySelector('#search');
const buttons = [...document.querySelectorAll('[data-filter]')];
const cards = [...document.querySelectorAll('.deviation')];
let filter = 'all';

function update() {
  let visible = 0;
  for (const card of cards) {
    const matchesStatus = filter === 'all' || card.dataset.status === filter;
    const matchesText = card.dataset.search.includes(search.value.toLocaleLowerCase());
    card.hidden = !(matchesStatus && matchesText);
    if (!card.hidden) visible++;
  }
  document.querySelector('#visible-count').textContent = `${visible} desvios visíveis`;
  for (const button of buttons) {
    button.setAttribute('aria-pressed', button.dataset.filter === filter);
  }
}

search.addEventListener('input', update);
for (const button of buttons) {
  button.addEventListener('click', () => {
    filter = button.dataset.filter;
    update();
  });
}
update();
